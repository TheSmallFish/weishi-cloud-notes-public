
from pydantic import ValidationError
from sqlalchemy import and_, delete, select
from sqlalchemy.orm import defer

from ..accounts.models import Account, Role
from ..courses.models import Course, CourseMember
from ..courses.retention import COURSE_SETTINGS_EVENT, course_delete_blockers, course_has_activity
from ..courses.service import generate_join_code
from .access import utc_now, active_course, active_member, course_scope, effective_deadline, fail, has_role, require_role, task_scope, timestamp, utc
from .events import active_students, assign, event, notify, set_membership, task_students
from .models import ClassMeeting, Material, Notice, Participation, Report, StudentRequest, Task, TeachingEvent, Template
from .request_effects import apply_makeup_decision, apply_withdrawal_decision, release_manual_extension
from .schemas import Definition, TaskInput


def template_view(template):
    return {"id": template.id, "title": template.title, "detail": template.detail,
            "definition": template.definition, "updated_at": timestamp(template.updated_at)}


def template_list(db, actor):
    if not (has_role(actor, Role.ADMIN) or has_role(actor, Role.TEACHER)):
        fail("FORBIDDEN", 403)
    return [template_view(item) for item in db.scalars(select(Template).order_by(Template.id.desc()))]


def save_template(db, actor, body, template_id=None):
    require_role(actor, Role.ADMIN)
    if template_id is None:
        template = Template(maintainer_id=actor.id)
        db.add(template)
    else:
        template = db.get(Template, template_id, with_for_update=True)
        if template is None:
            fail("NOT_FOUND", 404)
    template.title = body.title
    template.detail = body.detail
    template.definition = body.definition.model_dump(mode="json")
    template.updated_at = utc_now()
    db.flush()
    return template_view(template)


def delete_template(db, actor, template_id):
    require_role(actor, Role.ADMIN)
    template = db.get(Template, template_id, with_for_update=True)
    if template is None:
        fail("NOT_FOUND", 404)
    db.delete(template)


def task_view(task, assignment=None, report=None):
    return {
        "id": task.id, "course_id": task.course_id, "title": task.title, "detail": task.detail,
        "status": task.status, "definition": task.definition, "students": task.selected_students,
        "due_at": timestamp(task.due_at),
        "effective_due": timestamp(effective_deadline(task, assignment, report)),
        "exempt": assignment.exempt if assignment else False,
    }


def report_owed(course, task_status, left_at, enabled, exempt, report_state):
    """Count outstanding first submissions separately from returned reports."""
    return (course.archived_at is None and task_status == "published"
            and left_at is None and enabled and not exempt and report_state in (None, "draft"))


def teacher_task_counts(db, course, tasks, now):
    statuses = {task.id: task.status for task in tasks}
    counts = {key: {"pending": 0, "returned": 0, "return_overdue": 0, "owed": 0} for key in statuses}
    if not counts:
        return counts

    query = (select(Participation.task_id, Participation.exempt, CourseMember.left_at, Account.enabled,
                    Report.state, Report.return_due)
             .join(Account, Account.id == Participation.student_id)
             .join(CourseMember, and_(CourseMember.account_id == Account.id, CourseMember.course_id == course.id))
             .outerjoin(Report, and_(Report.task_id == Participation.task_id, Report.student_id == Account.id))
             .where(Participation.task_id.in_(counts)))
    for task_id, exempt, left_at, enabled, state, return_due in db.execute(query):
        stats = counts[task_id]
        if report_owed(course, statuses[task_id], left_at, enabled, exempt, state):
            stats["owed"] += 1
        if state in ("submitted", "reviewing"):
            stats["pending"] += 1
        if state == "returned":
            stats["returned"] += 1
            if return_due is not None and now >= return_due:
                stats["return_overdue"] += 1

    return counts


def course_tasks(db, actor, course, teacher, now):
    course_id = course.id
    if teacher:
        tasks = db.scalars(select(Task).where(Task.course_id == course_id).order_by(Task.id.desc())).all()
        counts = teacher_task_counts(db, course, tasks, now)
        rows = [{**task_view(task), **counts[task.id]} for task in tasks]
    else:
        enrolled = db.execute(
            select(Task, Participation, Report).join(Participation, and_(
                Participation.task_id == Task.id, Participation.student_id == actor.id,
            )).outerjoin(Report, and_(Report.task_id == Task.id, Report.student_id == actor.id))
            .options(defer(Report.draft))
            .where(Task.course_id == course_id, Task.status != "draft").order_by(Task.id.desc())
        )
        rows = [
            {**task_view(task, assignment, report), "report_state": report.state if report else "draft"}
            for task, assignment, report in enrolled
        ]
    if not rows:
        return rows

    by_task = {row["id"]: row for row in rows}
    meetings = db.execute(
        select(ClassMeeting.task_id, ClassMeeting.starts_at, ClassMeeting.place, ClassMeeting.students)
        .where(ClassMeeting.task_id.in_(by_task), ClassMeeting.starts_at >= now)
        .order_by(ClassMeeting.starts_at, ClassMeeting.id)
    )
    for task_id, starts_at, place, students in meetings:
        row = by_task[task_id]
        if "next_meeting" not in row and (teacher or students is None or actor.id in students):
            row["next_meeting"] = {"starts_at": timestamp(starts_at), "place": place}
    return rows


def course_overview(db, actor, course_id, q=""):
    course, teacher, member = course_scope(db, actor, course_id)
    tasks = course_tasks(db, actor, course, teacher, utc_now())
    delete_blockers = course_delete_blockers(db, course) if teacher else []
    member_rows = []
    if teacher:
        members = db.execute(select(CourseMember, Account).join(Account, Account.id == CourseMember.account_id)
                             .where(CourseMember.course_id == course_id).order_by(Account.personnel_id))
        query_text = q.casefold()
        member_rows = [
            {"id": account.id, "name": account.display_name, "personnel_id": account.personnel_id,
             "active": link.left_at is None, "account_deleted": account.deleted_at is not None,
             "account_enabled": account.enabled,
             "source": link.source, "joined_at": timestamp(link.joined_at),
             "left_at": timestamp(link.left_at)}
            for link, account in members if query_text in (account.display_name + " " + account.personnel_id).casefold()
        ]
    announcements = [
        {"id": row.id, "message": row.payload["message"], "created_at": timestamp(row.created_at)}
        for row in db.scalars(select(TeachingEvent).where(
            TeachingEvent.course_id == course_id, TeachingEvent.kind == "announcement",
        ).order_by(TeachingEvent.id.desc()))
    ]
    request_query = (select(StudentRequest, Account.display_name)
                     .join(Account, Account.id == StudentRequest.student_id)
                     .where(StudentRequest.course_id == course_id).order_by(StudentRequest.id.desc()))
    if not teacher:
        request_query = request_query.where(StudentRequest.student_id == actor.id)
    return {
        "id": course.id, "code": course.institution_code or str(course.id), "name": course.name,
        "term": course.term, "description": course.description,
        "archived": course.archived_at is not None, "teacher": teacher, "active": teacher or member.left_at is None,
        "join_mode": course.join_mode, "join_code": course.join_code if teacher else None,
        "can_delete": teacher and not delete_blockers, "delete_blockers": delete_blockers,
        "tasks": tasks, "members": member_rows, "announcements": announcements,
        "requests": [request_view(row, student) for row, student in db.execute(request_query)],
    }


def request_view(row, student):
    effect = row.approval_effect or {}
    return {"id": row.id, "task_id": row.task_id, "meeting_id": row.meeting_id, "kind": row.kind,
            "student": student, "student_id": row.student_id, "reason": row.reason, "status": row.status,
            "evidence_id": row.evidence_id, "decision": row.decision, "created_at": timestamp(row.created_at),
            "decided_at": timestamp(row.decided_at), "makeup_id": effect.get("makeup_id"),
            "extension_at": effect.get("extension", {}).get("after"),
            "legacy_makeup": row.kind == "makeup" and row.status == "approved" and row.approval_effect is None}


def update_course(db, actor, course_id, body):
    course, _, _ = course_scope(db, actor, course_id, lock=True, teacher=True)
    active_course(course)
    old = {"name": course.name, "description": course.description, "join_mode": course.join_mode}
    course.name, course.description, course.join_mode = body.name, body.description, body.join_mode
    if body.join_mode == "code" and (course.join_code is None or body.renew_code):
        course.join_code = generate_join_code()
    elif body.join_mode != "code":
        course.join_code = None
    event(db, actor, course.id, COURSE_SETTINGS_EVENT, {"before": old, "join_mode": course.join_mode})
    return {"id": course.id, "join_code": course.join_code}


def update_member(db, actor, course_id, body):
    course, _, _ = course_scope(db, actor, course_id, lock=True, teacher=True)
    active_course(course)
    student = db.scalar(select(Account).where(Account.personnel_id == body.personnel_id))
    if student is None or not has_role(student, Role.STUDENT) or (body.active and not student.enabled):
        fail("PERSONNEL_NOT_FOUND", 404)
    return set_membership(db, actor, course, student, body.active, body.reason, "teacher")


def announcement(db, actor, course_id, message):
    course, _, _ = course_scope(db, actor, course_id, lock=True, teacher=True)
    active_course(course)
    event(db, actor, course_id, "announcement", {"message": message}, public=True)
    notify(db, course_id, active_students(db, course_id), message)
    return {"saved": True}


def archive_course(db, actor, course_id, reason):
    course, _, _ = course_scope(db, actor, course_id, lock=True, teacher=True)
    if course.archived_at is None:
        course.archived_at = utc_now()
        event(db, actor, course.id, "course_archived", {"reason": reason}, public=True)
        notify(db, course.id, active_students(db, course.id), "课程已结课，历史材料可继续查询")
    return {"archived_at": timestamp(course.archived_at)}


def delete_empty_course(db, actor, course_id):
    course, _, _ = course_scope(db, actor, course_id, lock=True, teacher=True)
    active_course(course)
    if course_has_activity(db, course.id):
        fail("COURSE_HAS_HISTORY")
    db.execute(delete(TeachingEvent).where(
        TeachingEvent.course_id == course.id, TeachingEvent.kind == COURSE_SETTINGS_EVENT,
    ))
    db.delete(course)


def save_task(db, actor, course_id, body, task_id=None):
    course, _, _ = course_scope(db, actor, course_id, lock=True, teacher=True)
    active_course(course)
    due = utc(body.due_at)
    if due <= utc_now():
        fail("INVALID_DEADLINE", 422)
    if body.students is not None and not set(body.students) <= set(active_students(db, course_id)):
        fail("INVALID_PARTICIPANTS", 422)
    if task_id is None:
        task = Task(course_id=course_id, status="draft", created_at=utc_now())
        db.add(task)
    else:
        task = db.get(Task, task_id)
        if task is None or task.course_id != course_id:
            fail("TASK_NOT_FOUND", 404)
        if task.status != "draft":
            fail("TASK_LOCKED")
    task.title, task.detail, task.due_at = body.title, body.detail, due
    task.definition = body.definition.model_dump(mode="json")
    task.selected_students = body.students
    db.flush()
    return task_view(task)


def delete_draft_task(db, actor, task_id):
    task, course, _, _, _ = task_scope(db, actor, task_id, lock=True, teacher=True)
    active_course(course)
    if task.status != "draft":
        fail("TASK_LOCKED")
    db.execute(delete(Material).where(Material.task_id == task.id))
    db.delete(task)


def stored_definition(raw):
    try:
        return Definition.model_validate(raw)
    except ValidationError:
        fail("INVALID_DEFINITION", 422)


def batch_tasks(db, actor, body):
    template = db.get(Template, body.template_id)
    if template is None:
        fail("NOT_FOUND", 404)
    data = TaskInput(title=template.title, detail=template.detail, due_at=body.due_at,
                     definition=stored_definition(template.definition))
    return [save_task(db, actor, course_id, data) for course_id in sorted(body.course_ids)]


def publish_task(db, actor, task_id):
    task, course, _, _, _ = task_scope(db, actor, task_id, lock=True, teacher=True)
    active_course(course)
    if task.status == "published":
        return task_view(task)
    if task.status != "draft" or utc_now() >= task.due_at:
        fail("TASK_LOCKED")
    stored_definition(task.definition)
    active = active_students(db, course.id)
    students = active if task.selected_students is None else [student for student in active if student in task.selected_students]
    if task.selected_students is not None and not students:
        fail("TASK_RECIPIENTS_REQUIRED", 422)
    for student in students:
        assign(db, task.id, student)
    task.status = "published"
    event(db, actor, course.id, "task_published", {"title": task.title}, task.id, public=True)
    notify(db, course.id, students, f"实验已发布：{task.title}", task.id)
    return task_view(task)


def change_task(db, actor, task_id, body=None, reason=None):
    task, course, _, _, _ = task_scope(db, actor, task_id, lock=True, teacher=True)
    active_course(course)
    if task.status != "published":
        fail("TASK_LOCKED")
    if body is None:
        task.status = "withdrawn"
        kind = "task_withdrawn"
        change = {"reason": reason}
    else:
        if utc(body.due_at) <= utc_now():
            fail("INVALID_DEADLINE", 422)
        kind = "task_updated"
        change = {"reason": body.reason, "before": {"due_at": timestamp(task.due_at), "detail": task.detail},
                  "after": {"due_at": timestamp(utc(body.due_at)), "detail": body.detail}}
        task.due_at, task.detail = utc(body.due_at), body.detail
    event(db, actor, course.id, kind, change, task.id, public=True)
    notify(db, course.id, task_students(db, task.id), f"实验安排已更新：{task.title}", task.id)
    return task_view(task)


def update_participation(db, actor, task_id, student_id, body):
    task, course, _, _, _ = task_scope(db, actor, task_id, lock=True, teacher=True)
    active_course(course)
    if task.status != "published" or student_id not in active_students(db, course.id):
        fail("INVALID_PARTICIPANTS", 422)
    added = db.get(Participation, (task.id, student_id)) is None
    extension = utc(body.extension_at) if body.extension_at else None
    if added and not body.exempt and utc_now() >= (extension or task.due_at):
        fail("ASSIGNMENT_DEADLINE_PASSED", 422)
    assignment = assign(db, task.id, student_id)
    if assignment.extension_at != extension:
        release_manual_extension(db, task.id, student_id)
    assignment.extension_at, assignment.exempt = extension, body.exempt
    payload = {"student_id": student_id, "extension_at": timestamp(assignment.extension_at),
               "exempt": body.exempt, "reason": body.reason, "added": added}
    event(db, actor, course.id, "participation", payload, task.id)
    message = "实验已补派" if added else "个人实验安排已更新"
    notify(db, course.id, [student_id], f"{message}：{task.title}", task.id)
    return payload


def create_request(db, actor, course_id, body):
    course, teacher, member = course_scope(db, actor, course_id, lock=True)
    if teacher:
        fail("FORBIDDEN", 403)
    active_course(course)
    active_member(member)
    task_id = body.task_id
    if body.kind == "makeup" and body.meeting_id is not None:
        fail("INVALID_INPUT", 422)
    if body.meeting_id is not None:
        meeting = db.get(ClassMeeting, body.meeting_id)
        if meeting is None or (meeting.students is not None and actor.id not in meeting.students):
            fail("NOT_FOUND", 404)
        if task_id is not None and task_id != meeting.task_id:
            fail("INVALID_INPUT", 422)
        task_id = meeting.task_id
    if body.kind == "withdrawal":
        if task_id is not None or body.evidence_id is not None:
            fail("INVALID_INPUT", 422)
    elif task_id is None or (body.kind in ("leave", "checkin") and body.meeting_id is None):
        fail("INVALID_INPUT", 422)
    else:
        task, _, _, _, _ = task_scope(db, actor, task_id)
        if task.course_id != course_id or task.status != "published":
            fail("FORBIDDEN", 403)
    existing = db.scalar(select(StudentRequest).where(
        StudentRequest.course_id == course_id, StudentRequest.student_id == actor.id, StudentRequest.kind == body.kind,
        StudentRequest.task_id == task_id, StudentRequest.meeting_id == body.meeting_id, StudentRequest.status == "pending",
    ))
    if existing:
        return request_view(existing, actor.display_name)
    if body.evidence_id is not None:
        proof = db.get(Material, body.evidence_id)
        if proof is None or proof.task_id != task_id or proof.author_id != actor.id or proof.kind != "request":
            fail("INVALID_MATERIALS", 422)
    row = StudentRequest(course_id=course_id, student_id=actor.id, task_id=task_id, meeting_id=body.meeting_id,
                         evidence_id=body.evidence_id, kind=body.kind, reason=body.reason,
                         status="pending", created_at=utc_now())
    db.add(row)
    db.flush()
    notify(db, course_id, [course.teacher_id], f"{actor.display_name} 提交了申请", task_id)
    return request_view(row, actor.display_name)


def decide_request(db, actor, course_id, request_id, body):
    from .sessions import set_attendance

    course, _, _ = course_scope(db, actor, course_id, lock=True, teacher=True)
    active_course(course)
    row = db.get(StudentRequest, request_id)
    if row is None or row.course_id != course.id:
        fail("NOT_FOUND", 404)
    student = db.get(Account, row.student_id)
    before = {"status": row.status, "decision": row.decision, "effect": row.approval_effect}
    if row.kind in ("leave", "checkin") and (body.approved or row.status == "approved"):
        attendance = ("excused" if row.kind == "leave" else "present") if body.approved else body.attendance_status
        if attendance is None:
            fail("ATTENDANCE_REVIEW_REQUIRED", 422)
        meeting = db.get(ClassMeeting, row.meeting_id)
        set_attendance(db, actor, course, meeting, student.id, attendance, body.decision)
    elif row.kind == "withdrawal":
        row.approval_effect = apply_withdrawal_decision(db, actor, course, row, student, body)
    elif row.kind == "makeup":
        row.approval_effect = apply_makeup_decision(db, row, body)
    row.status = "approved" if body.approved else "rejected"
    row.decision, row.decided_at, row.decided_by = body.decision, utc_now(), actor.id
    after = {"status": row.status, "decision": row.decision, "effect": row.approval_effect}
    event(db, actor, course.id, "request_decided", {"request_id": row.id, "before": before, "after": after}, row.task_id)
    notify(db, course.id, [student.id], f"申请已处理：{row.decision}", row.task_id)
    return request_view(row, student.display_name)


def notices(db, actor):
    return [
        {"id": item.id, "course_id": item.course_id, "task_id": item.task_id, "version_id": item.version_id,
         "message": item.message, "created_at": timestamp(item.created_at), "read": item.read_at is not None}
        for item in db.scalars(select(Notice).where(Notice.recipient_id == actor.id).order_by(Notice.id.desc()))
    ]


def mark_read(db, actor, notice_id):
    item = db.get(Notice, notice_id)
    if item is None or item.recipient_id != actor.id:
        fail("NOT_FOUND", 404)
    item.read_at = item.read_at or utc_now()
    return {"read": True}
