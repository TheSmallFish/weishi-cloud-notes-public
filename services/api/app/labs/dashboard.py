from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import load_only

from ..accounts.models import Account, AccountRole, Role
from ..courses.models import Course, CourseMember
from ..courses.service import student_rows, student_workspace, teacher_rows, teacher_workspace, teaching_views
from .access import effective_deadline, require_role, timestamp, utc_now
from .imports import pending_confirmation
from .models import Checkin, ClassMeeting, Notice, Participation, Quiz, QuizAttempt, Report, StudentRequest, Task


RECENT_NOTICES = 4
REVIEW_STATES = ("submitted", "reviewing")
TEACHER_PRIORITY = {"review": 0, "overdue-return": 1, "requests": 2, "draft": 3}


def item(kind, course, *, task=None, tab=None, at=None, **details):
    return {
        "kind": kind, "course_id": course.id, "course": course.name, "task_id": task.id if task else None,
        "title": task.title if task else course.name, "tab": tab, "at": timestamp(at), **details,
    }


def student_actions(db, actor, courses, tasks, assignments, now):
    report_query = (
        select(Report)
        .options(load_only(Report.task_id, Report.state, Report.return_due))
        .where(Report.task_id.in_(tasks), Report.student_id == actor.id)
    )
    reports = {row.task_id: row for row in db.scalars(report_query)}
    actions = []
    for task_id, task in tasks.items():
        assignment = assignments[task_id]
        report = reports.get(task_id)
        if not assignment.exempt and (report is None or report.state in ("draft", "returned")):
            due = effective_deadline(task, assignment, report)
            actions.append(item("revision" if report is not None and report.state == "returned" else "report",
                                courses[task.course_id], task=task, tab="report", at=due, overdue=now >= due))

    quizzes = db.scalars(select(Quiz).outerjoin(QuizAttempt, and_(
        QuizAttempt.task_id == Quiz.task_id, QuizAttempt.student_id == actor.id,
    )).where(Quiz.task_id.in_(tasks), Quiz.opens_at <= now, Quiz.closes_at > now, QuizAttempt.submitted_at.is_(None)))
    for quiz in quizzes:
        task = tasks[quiz.task_id]
        actions.append(item("quiz", courses[task.course_id], task=task, tab="quiz", at=quiz.closes_at))
    return actions


def teacher_actions(db, courses, tasks, now):
    actions = [
        item("draft", courses[task.course_id], task=task, tab="overview") for task in tasks.values() if task.status == "draft"
    ]
    for task_id, count in db.execute(select(Report.task_id, func.count()).where(
        Report.task_id.in_(tasks), Report.state.in_(REVIEW_STATES),
    ).group_by(Report.task_id)):
        task = tasks[task_id]
        actions.append(item("review", courses[task.course_id], task=task, tab="review", count=count))
    for task_id, count in db.execute(select(Report.task_id, func.count()).where(
        Report.task_id.in_(tasks), Report.state == "returned", Report.return_due <= now,
    ).group_by(Report.task_id)):
        task = tasks[task_id]
        actions.append(item("overdue-return", courses[task.course_id], task=task, tab="review",
                            review_filter="overdue-return", count=count, overdue=True))
    for course_id, count in db.execute(select(StudentRequest.course_id, func.count()).where(
        StudentRequest.course_id.in_(courses), StudentRequest.status == "pending",
    ).group_by(StudentRequest.course_id)):
        actions.append(item("requests", courses[course_id], tab="requests", count=count))
    return actions


def schedule(db, actor, courses, tasks, teacher, now):
    upcoming = []
    can_sign = []
    query = (select(ClassMeeting, Checkin.status)
             .outerjoin(Checkin, and_(Checkin.meeting_id == ClassMeeting.id, Checkin.student_id == actor.id))
             .where(ClassMeeting.task_id.in_(tasks), or_(ClassMeeting.starts_at >= now, ClassMeeting.closes_at > now))
             .order_by(ClassMeeting.starts_at, ClassMeeting.id))
    for meeting, checkin in db.execute(query):
        if not teacher and meeting.students is not None and actor.id not in meeting.students:
            continue
        task = tasks[meeting.task_id]
        course = courses[task.course_id]
        if task.status != "published":
            continue
        upcoming.append(item("meeting", course, task=task, tab="meetings", at=meeting.starts_at,
                             meeting_id=meeting.id, label=meeting.label, place=meeting.place))
        if not teacher and checkin is None and meeting.opens_at <= now < meeting.closes_at:
            can_sign.append(item("checkin", course, task=task, tab="meetings", at=meeting.closes_at,
                                 meeting_id=meeting.id, label=meeting.label, place=meeting.place))
    return upcoming, can_sign


def admin_overview(db, actor):
    require_role(actor, Role.ADMIN)
    query = select(AccountRole.role, func.count()).join(Account, Account.id == AccountRole.account_id)
    counts = dict(db.execute(query.where(Account.deleted_at.is_(None)).group_by(AccountRole.role)).all())
    pending_count, latest_pending_id = pending_confirmation(db, actor)
    return {
        "roles": {role.value: counts.get(role.value, 0) for role in Role},
        "pending_imports": pending_count,
        "latest_pending_import_id": latest_pending_id,
    }


def dashboard_courses(db, actor, teacher, preview_size):
    if preview_size is None:
        workspace = (teacher_workspace(db, actor) if teacher
                     else student_workspace(db, actor, "", include_available=False))
        active = {row.id: row for row in workspace.mine if not (row.archived or row.historical)}
        return active, list(active.values())

    # Tasks and meetings cover all current courses, even those beyond the preview.
    query = (teacher_rows(actor) if teacher else
             student_rows(actor).where(CourseMember.account_id.is_not(None), CourseMember.left_at.is_(None)))
    active = query.where(Course.archived_at.is_(None)).order_by(Course.id.desc())
    names = active.with_only_columns(Course.id, Course.name, maintain_column_froms=True)
    courses = {row.id: row for row in db.execute(names)}
    rows = db.execute(active.limit(preview_size))
    if teacher:
        preview = [{"id": row.id, "name": row.name, "term": row.term, "member_count": row.member_count}
                   for row in teaching_views(rows, actor)]
    else:
        preview = [{"id": row.id, "name": row.name, "term": row.term, "teacher_name": name}
                   for row, name, _, _ in rows]
    return courses, preview


def home(db, actor, role, preview_size=None):
    require_role(actor, role)
    teacher = role == Role.TEACHER
    courses, preview = dashboard_courses(db, actor, teacher, preview_size)
    query = select(Task).where(Task.course_id.in_(courses)).order_by(Task.id.desc())
    now = utc_now()
    if teacher:
        tasks = {task.id: task for task in db.scalars(query)}
        actions = teacher_actions(db, courses, tasks, now)
    else:
        rows = db.execute(query.add_columns(Participation).join(Participation, Participation.task_id == Task.id)
                          .where(Participation.student_id == actor.id, Task.status == "published")).all()
        tasks = {task.id: task for task, _ in rows}
        actions = student_actions(db, actor, courses, tasks, {task.id: row for task, row in rows}, now)

    meetings, checkins = schedule(db, actor, courses, tasks, teacher, now)
    actions.extend(checkins)
    notice_query = select(Notice).where(Notice.recipient_id == actor.id)
    unread = db.scalar(select(func.count()).select_from(Notice).where(
        Notice.recipient_id == actor.id, Notice.read_at.is_(None),
    ))
    return {
        "courses": preview, "course_count": len(courses), "meetings": meetings,
        "actions": sorted(actions, key=lambda row: (TEACHER_PRIORITY[row["kind"]], row["title"])) if teacher else
            sorted(actions, key=lambda row: (bool(row.get("overdue")), row["at"], row["title"])),
        "unread": unread,
        "notices": [{"id": row.id, "message": row.message, "at": timestamp(row.created_at), "read": row.read_at is not None}
                    for row in db.scalars(notice_query.order_by(Notice.id.desc()).limit(RECENT_NOTICES))],
    }
