from sqlalchemy import select

from ..accounts.models import Account, Role
from .access import active_course, effective_deadline, fail, has_role, require_role, student_task, task_scope, timestamp, utc, utc_now, writable_report
from .events import event, notify
from .journal import journal_data, material_view
from .models import Discussion, FeedbackSnippet, Journal, Material, Report, ReportVersion, Review, TeachingEvent


def find_report(db, task_id, student_id):
    return db.scalar(select(Report).where(Report.task_id == task_id, Report.student_id == student_id))


def empty_draft():
    return {"mode": "form", "pdf_id": None, "sections": {}, "file_ids": [], "include_record": True}


def report_view(report):
    if report is None:
        return {"state": "draft", "revision": 0, "active_number": 0,
                **empty_draft(), "return_note": None, "return_due": None}
    return {"id": report.id, "state": report.state, "revision": report.draft_revision,
            "active_number": report.active_number, **empty_draft(), **report.draft,
            "return_note": report.return_note, "return_due": timestamp(report.return_due)}


def save_report(db, actor, task_id, body):
    task, course, member, assignment = student_task(db, actor, task_id, lock=True)
    writable_report(task, course, member, assignment)
    report = find_report(db, task.id, actor.id)
    if body.revision != (report.draft_revision if report else 0):
        fail("REPORT_CONFLICT", 409, server=report_view(report))
    if not set(body.sections) <= {section["key"] for section in task.definition["sections"]}:
        fail("INVALID_INPUT", 422)
    if body.file_ids:
        qualified = db.scalars(select(Material.id).where(
            Material.id.in_(body.file_ids), Material.author_id == actor.id,
            Material.task_id == task.id, Material.kind == "journal",
        )).all()
        if set(qualified) != body.file_ids:
            fail("INVALID_MATERIALS", 422)
    pdf_id = body.pdf_id if body.mode == "pdf" else None
    if pdf_id is not None:
        pdf = db.get(Material, pdf_id)
        if pdf is None or (pdf.author_id, pdf.task_id, pdf.kind) != (actor.id, task.id, "report"):
            fail("INVALID_MATERIALS", 422)
    if report is None:
        report = Report(task_id=task.id, student_id=actor.id, state="draft", active_number=0)
        db.add(report)
    report.draft = {
        "mode": body.mode, "pdf_id": pdf_id, "sections": body.sections,
        "file_ids": sorted(body.file_ids), "include_record": body.include_record,
    }
    report.draft_revision = body.revision + 1
    db.flush()
    return report_view(report)


def clear_report_draft(db, actor, task_id, revision):
    task, course, member, assignment = student_task(db, actor, task_id, lock=True)
    writable_report(task, course, member, assignment)
    report = find_report(db, task.id, actor.id)
    if report is not None and report.state != "draft":
        fail("REPORT_LOCKED")
    current = report_view(report)
    if current["revision"] != revision:
        fail("REPORT_CONFLICT", 409, server=current)
    if report is not None:
        report.draft = empty_draft()
        report.draft_revision += 1
    return report_view(report)


def make_snapshot(db, actor, task, report, journal):
    source = report_view(report)
    pdf = db.get(Material, source["pdf_id"]) if source["pdf_id"] else None
    if source["mode"] == "pdf":
        missing = [] if pdf else ["PDF 正文"]
    else:
        missing = [section["label"] for section in task.definition["sections"]
                   if section["required"] and not source["sections"].get(section["key"], "").strip()]
    stored = journal_data(journal)
    if task.definition["require_record"] and (not source["include_record"] or not any(
        any(value is not None for value in row["values"].values()) for row in stored["rows"]
    )):
        missing.append("实验读数")
    materials = db.scalars(select(Material).where(Material.id.in_(source["file_ids"])).order_by(Material.id)).all()
    snapshot = {
        "student": actor.display_name, "personnel_id": actor.personnel_id, "task_title": task.title,
        "task_detail": task.detail, "definition": task.definition, "mode": source["mode"],
        "sections": source["sections"] if source["mode"] == "form" else {},
        "pdf": material_view(pdf) if pdf else None,
        "record": stored if source["include_record"] else None, "materials": [material_view(item) for item in materials],
        "file_ids": [*source["file_ids"], pdf.id] if pdf else source["file_ids"],
    }
    return snapshot, missing


def preview_report(db, actor, task_id):
    task, _, _, _ = student_task(db, actor, task_id)
    report = find_report(db, task.id, actor.id)
    journal = db.get(Journal, (task.id, actor.id))
    snapshot, missing = make_snapshot(db, actor, task, report, journal)
    return {"snapshot": snapshot, "missing": missing, "draft_revision": report.draft_revision if report else 0,
            "journal_revision": journal.revision if journal else 0}


def receipt(version):
    return {"id": version.id, "number": version.number, "submitted_at": timestamp(version.submitted_at)}


def submit_report(db, actor, task_id, body):
    task, course, member, assignment = student_task(db, actor, task_id, lock=True)
    report = find_report(db, task.id, actor.id)
    if report is None:
        fail("REPORT_INCOMPLETE", 422)
    key = str(body.request_key)
    prior = db.scalar(select(ReportVersion).where(ReportVersion.report_id == report.id, ReportVersion.request_key == key))
    if prior is not None:
        return receipt(prior)
    writable_report(task, course, member, assignment)
    if report.state not in ("draft", "submitted", "returned"):
        fail("REPORT_LOCKED")
    due = effective_deadline(task, assignment, report)
    if utc_now() >= due:
        fail("DEADLINE_PASSED")
    journal = db.get(Journal, (task.id, actor.id))
    if body.draft_revision != report.draft_revision or body.journal_revision != (journal.revision if journal else 0):
        fail("REPORT_PREVIEW_STALE")
    snapshot, missing = make_snapshot(db, actor, task, report, journal)
    if missing:
        fail("REPORT_INCOMPLETE", 422, missing=missing)
    record = ReportVersion(report_id=report.id, number=report.active_number + 1, request_key=key,
                           snapshot=snapshot, submitted_at=utc_now())
    report.active_number, report.state = record.number, "submitted"
    report.return_due, report.return_note = None, None
    db.add(record)
    db.flush()
    notify(db, course.id, [course.teacher_id], f"{actor.display_name} 提交了实验报告", task.id, record.id)
    return receipt(record)


def version_scope(db, actor, version_id, lock=False, teacher=False):
    row = db.get(ReportVersion, version_id)
    if row is None:
        fail("NOT_FOUND", 404)
    report = db.get(Report, row.report_id)
    task, course, instructor, _, _ = task_scope(db, actor, report.task_id, lock=lock, teacher=teacher)
    if not instructor and report.student_id != actor.id:
        fail("FORBIDDEN", 403)
    if lock:
        db.refresh(report)
    return row, report, task, course


def review_view(row, teacher):
    if row is None or (row.published_at is None and not teacher):
        return None
    return {"marks": row.marks, "feedback": row.feedback, "score": row.score,
            "published_at": timestamp(row.published_at), "edited_at": timestamp(row.edited_at)}


def version_view(db, actor, version_id):
    row, report, task, course = version_scope(db, actor, version_id)
    teacher = course.teacher_id == actor.id and has_role(actor, Role.TEACHER)
    review = db.get(Review, row.id)
    return {**receipt(row), "snapshot": row.snapshot, "review": review_view(review, teacher),
            "state": report.state, "current": row.number == report.active_number, "task_id": task.id,
            "history": [
                receipt(item) for item in db.scalars(select(ReportVersion).where(
                    ReportVersion.report_id == report.id).order_by(ReportVersion.number.desc())
                )
            ]}


def start_review(db, actor, version_id):
    row, report, _, course = version_scope(db, actor, version_id, lock=True, teacher=True)
    active_course(course)
    if row.number != report.active_number:
        fail("REPORT_VERSION_CHANGED")
    if report.state not in ("submitted", "reviewing"):
        fail("REPORT_LOCKED")
    report.state = "reviewing"
    return {"state": report.state}


def save_review(db, actor, version_id, body):
    row, report, task, course = version_scope(db, actor, version_id, lock=True, teacher=True)
    if row.number != report.active_number:
        fail("REPORT_VERSION_CHANGED")
    review = db.get(Review, row.id)
    key = str(body.request_key)
    previous = db.scalar(select(TeachingEvent).where(
        TeachingEvent.task_id == task.id, TeachingEvent.kind.in_(("grade_published", "grade_corrected")),
        TeachingEvent.payload["request_key"].as_string() == key,
        TeachingEvent.payload["version_id"].as_integer() == row.id,
    ))
    if previous is not None:
        return previous.payload["after"]
    if review is not None and review.request_key == key:
        return review_view(review, True)
    change = report.state == "graded"
    if not change:
        active_course(course)
        if report.state != "reviewing":
            fail("REPORT_LOCKED")
    if change and (not body.publish or not body.reason):
        fail("REASON_REQUIRED", 422)
    rubric = {item["key"]: item["max_score"] for item in row.snapshot["definition"]["rubric"]}
    if any(key not in rubric or not 0 <= score <= rubric[key] for key, score in body.marks.items()):
        fail("INVALID_SCORE", 422)
    if body.publish and set(body.marks) != set(rubric):
        fail("MISSING_SCORE", 422)
    before = review_view(review, True)
    if review is None:
        review = Review(version_id=row.id)
        db.add(review)
    review.marks, review.feedback, review.edited_at, review.request_key = body.marks, body.feedback, utc_now(), key
    if body.publish:
        review.published_at = review.published_at or utc_now()
        review.score = sum(body.marks.values())
        report.state = "graded"
        event(db, actor, course.id, "grade_corrected" if change else "grade_published",
              {"version_id": row.id, "before": before, "after": review_view(review, True), "reason": body.reason,
               "request_key": key}, task.id)
        notify(db, course.id, [report.student_id], f"实验报告评价已更新：{task.title}", task.id, row.id)
    return review_view(review, True)


def return_report(db, actor, version_id, body):
    row, report, task, course = version_scope(db, actor, version_id, lock=True, teacher=True)
    active_course(course)
    if row.number != report.active_number:
        fail("REPORT_VERSION_CHANGED")
    if report.state != "reviewing" or utc(body.due_at) <= utc_now():
        fail("REPORT_LOCKED")
    report.state, report.return_note, report.return_due = "returned", body.note, utc(body.due_at)
    event(db, actor, course.id, "report_returned", {"version_id": row.id, "note": body.note,
          "due_at": timestamp(report.return_due)}, task.id)
    notify(db, course.id, [report.student_id], f"实验报告需修订：{task.title}", task.id, row.id)
    return report_view(report)


def discussion(db, actor, version_id):
    version_scope(db, actor, version_id)
    rows = db.execute(select(Discussion, Account.display_name).join(Account, Account.id == Discussion.author_id)
                      .where(Discussion.version_id == version_id).order_by(Discussion.id))
    return [message_view(item, author) for item, author in rows]


def message_view(row, author):
    return {"id": row.id, "author": author, "message": row.message, "created_at": timestamp(row.created_at)}


def post_message(db, actor, version_id, body):
    row, report, task, course = version_scope(db, actor, version_id, lock=True)
    key = str(body.request_key)
    item = db.scalar(select(Discussion).where(
        Discussion.version_id == version_id, Discussion.author_id == actor.id, Discussion.request_key == key,
    ))
    if item is None:
        item = Discussion(version_id=version_id, author_id=actor.id, request_key=key,
                          message=body.message, created_at=utc_now())
        db.add(item)
        db.flush()
        other = course.teacher_id if actor.id == report.student_id else report.student_id
        notify(db, course.id, [other], f"报告有新回复：{task.title}", task.id, row.id)
    return message_view(item, actor.display_name)


def snippets(db, actor):
    require_role(actor, Role.TEACHER)
    return [{"id": row.id, "text": row.text} for row in db.scalars(select(FeedbackSnippet).where(
        FeedbackSnippet.teacher_id == actor.id).order_by(FeedbackSnippet.id.desc()))]


def delete_snippet(db, actor, snippet_id):
    require_role(actor, Role.TEACHER)
    row = db.get(FeedbackSnippet, snippet_id, with_for_update=True)
    if row is None or row.teacher_id != actor.id:
        fail("NOT_FOUND", 404)
    db.delete(row)


def save_snippet(db, actor, text, snippet_id=None):
    require_role(actor, Role.TEACHER)
    if snippet_id is None:
        row = FeedbackSnippet(teacher_id=actor.id, text=text)
        db.add(row)
    else:
        row = db.get(FeedbackSnippet, snippet_id)
        if row is None or row.teacher_id != actor.id:
            fail("NOT_FOUND", 404)
        row.text = text
    db.flush()
    return {"id": row.id, "text": row.text}
