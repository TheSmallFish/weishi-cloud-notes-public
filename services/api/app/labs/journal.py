from io import BytesIO
from pathlib import PurePath

from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from sqlalchemy import select
from sqlalchemy.orm import defer

from .access import active_course, fail, find_report, student_task, task_scope, timestamp, utc_now, writable_report, writable_task
from .models import Journal, Material, Report, ReportVersion, StudentRequest


IMAGE_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
PDF_TYPE = "application/pdf"
PDF_SIGNATURE = b"%PDF-"


def journal_data(row):
    if row is None:
        return {"revision": 0, "rows": [], "steps": [], "notes": "", "saved_at": None}
    return {"revision": row.revision, "rows": row.rows, "steps": row.steps,
            "notes": row.notes, "saved_at": timestamp(row.saved_at)}


def material_view(item):
    return {"id": item.id, "name": item.name, "mime": item.mime, "kind": item.kind,
            "created_at": timestamp(item.created_at)}


def materials_for(db, task_id, kind, author_id=None):
    query = select(Material).options(defer(Material.content)).where(Material.task_id == task_id, Material.kind == kind)
    if author_id is not None:
        query = query.where(Material.author_id == author_id)
    return [material_view(item) for item in db.scalars(query.order_by(Material.id))]


def save_journal(db, actor, task_id, body):
    task, course, member, _ = student_task(db, actor, task_id, lock=True)
    writable_task(task, course, member)
    fields = {item["key"] for item in task.definition["fields"]}
    if any(not set(row.values) <= fields for row in body.rows) or any(
        step < 0 or step >= len(task.definition["steps"]) for step in body.steps
    ):
        fail("INVALID_INPUT", 422)
    row = db.get(Journal, (task.id, actor.id))
    server = journal_data(row)
    if body.revision != server["revision"]:
        fail("JOURNAL_CONFLICT", 409, server=server)
    if row is None:
        row = Journal(task_id=task.id, student_id=actor.id)
        db.add(row)
    row.revision = body.revision + 1
    row.rows = [reading.model_dump(mode="json") for reading in body.rows]
    row.steps, row.notes, row.saved_at = sorted(body.steps), body.notes, utc_now()
    return journal_data(row)


def validate_pdf(data):
    try:
        with PdfReader(BytesIO(data), strict=True) as document:
            if document.is_encrypted:
                fail("PDF_ENCRYPTED", 422)
            if not document.pages:
                fail("PDF_INVALID", 422)
    except (PyPdfError, OSError, ValueError, TypeError, KeyError, IndexError, RecursionError):
        fail("PDF_INVALID", 422)


def material_type(data, allow_pdf):
    if allow_pdf and data.startswith(PDF_SIGNATURE):
        validate_pdf(data)
        return PDF_TYPE
    try:
        with Image.open(BytesIO(data)) as image:
            mime = IMAGE_TYPES.get(image.format)
            image.verify()
            if mime is not None:
                return mime
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        pass
    fail("FILE_TYPE", 422)


def upload_material(db, actor, task_id, filename, data, kind):
    if kind == "task":
        task, course, _, _, _ = task_scope(db, actor, task_id, lock=True, teacher=True)
        active_course(course)
        if task.status not in ("draft", "published"):
            fail("TASK_LOCKED")
    else:
        task, course, member, assignment = student_task(db, actor, task_id, lock=True)
        if kind == "report":
            report = find_report(db, task.id, actor.id)
            writable_report(task, course, member, assignment, report)
        else:
            writable_task(task, course, member)
    name = PurePath(filename.replace("\\", "/")).name
    if not name or len(name) > 200 or any(ord(character) < 32 for character in name):
        fail("INVALID_INPUT", 422)
    mime = material_type(data, allow_pdf=kind != "journal")
    if kind == "report" and (mime != PDF_TYPE or PurePath(name).suffix.casefold() != ".pdf"):
        fail("FILE_TYPE", 422)
    row = Material(task_id=task.id, author_id=actor.id, kind=kind, name=name, mime=mime, content=data,
                   created_at=utc_now())
    db.add(row)
    db.flush()
    return material_view(row)


def remove_personal_material(db, actor, material_id):
    item = db.get(Material, material_id)
    if item is None or item.kind not in ("journal", "report") or item.author_id != actor.id:
        fail("NOT_FOUND", 404)
    task, course, member, _ = student_task(db, actor, item.task_id, lock=True)
    writable_task(task, course, member)
    item = db.get(Material, material_id, populate_existing=True, with_for_update=True)
    if item is None:
        return
    report = db.scalar(select(Report).where(Report.task_id == task.id, Report.student_id == actor.id))
    if report is not None:
        versions = db.scalars(select(ReportVersion.snapshot).where(ReportVersion.report_id == report.id))
        label = "PDF" if item.kind == "report" else "PHOTO"
        if any(material_id in snapshot["file_ids"] for snapshot in versions):
            fail(f"{label}_IN_VERSION")
        if material_id in report.draft["file_ids"] or material_id == report.draft.get("pdf_id"):
            fail(f"{label}_IN_DRAFT")
    db.delete(item)


def open_material(db, actor, material_id, version_id=None):
    from .reports import version_scope

    item = db.get(Material, material_id)
    if item is None:
        fail("NOT_FOUND", 404)
    if item.kind == "task":
        task_scope(db, actor, item.task_id)
    elif item.kind == "request":
        task, _, teacher, _, _ = task_scope(db, actor, item.task_id)
        if actor.id != item.author_id and (not teacher or db.scalar(select(StudentRequest.id).where(
            StudentRequest.course_id == task.course_id, StudentRequest.evidence_id == item.id,
        ).limit(1)) is None):
            fail("FORBIDDEN", 403)
    elif version_id is not None:
        version, report, _, _ = version_scope(db, actor, version_id)
        if report.task_id != item.task_id or item.id not in version.snapshot["file_ids"]:
            fail("FORBIDDEN", 403)
    elif actor.id == item.author_id:
        student_task(db, actor, item.task_id)
    else:
        fail("FORBIDDEN", 403)
    return item
