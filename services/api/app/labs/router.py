from typing import Annotated, Literal

from fastapi import HTTPException, APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel

from ..accounts.models import Account, Role
from ..accounts.router import Database
from ..courses.schemas import CodeInput
from ..settings import IMPORT_FILE_BYTES, IMPORT_ROWS, LAB_FILE_BYTES
from . import charts, dashboard, imports, journal, planning, quiz_import, reports, results, sessions
from .access import actor_of, fail, require_role
from .schemas import (
    Answers, ArchiveInput, AttendanceInput, CourseUpdate, DecisionInput, DiscussionInput,
    JournalInput, MeetingInput, MemberInput, Note, ParticipationInput, QUIZ_MAX_QUESTIONS, QuizInput, QuizQuestion, ReportDraft,
    RequestInput, ReturnInput, ReviewInput, SubmitInput, TaskBatch, TaskInput, TaskSchedule, TemplateInput,
)


router = APIRouter(prefix="/api/labs", tags=["实验教学"])
Scope = Literal["all", "active", "historical"]
Category = Literal["people", "courses", "teachers", "roster"]


class TextInput(BaseModel):
    text: Note


def current_actor(request: Request, db: Database) -> Account:
    return actor_of(request, db)


Actor = Annotated[Account, Depends(current_actor, scope="function")]


@router.get("/dashboard/admin")
def admin_dashboard(db: Database, actor: Actor):
    return dashboard.admin_overview(db, actor)


@router.get("/dashboard/{role}")
def home(role: Literal["student", "teacher"], db: Database, actor: Actor,
         preview_size: Annotated[int | None, Query(ge=1, le=20)] = None):
    return dashboard.home(db, actor, Role(role), preview_size)


async def uploaded_bytes(request: Request, limit: int) -> bytes:
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > limit:
            fail("FILE_TOO_LARGE", 413, limit=limit)
        data.extend(chunk)
    if not data:
        fail("FILE_EMPTY", 422)
    return bytes(data)


@router.get("/limits")
def file_limits(actor: Actor):
    return {"import_rows": IMPORT_ROWS, "import_bytes": IMPORT_FILE_BYTES, "material_bytes": LAB_FILE_BYTES}


@router.get("/templates")
def templates(db: Database, actor: Actor):
    return planning.template_list(db, actor)


@router.post("/templates")
def create_template(body: TemplateInput, db: Database, actor: Actor):
    return planning.save_template(db, actor, body)


@router.put("/templates/{template_id}")
def edit_template(template_id: int, body: TemplateInput, db: Database, actor: Actor):
    return planning.save_template(db, actor, body, template_id)


@router.delete("/templates/{template_id}", status_code=204, response_class=Response)
def delete_template(template_id: int, db: Database, actor: Actor):
    planning.delete_template(db, actor, template_id)


@router.post("/templates/generate")
def generate_tasks(body: TaskBatch, db: Database, actor: Actor):
    return planning.batch_tasks(db, actor, body)


@router.get("/courses/{course_id}")
def course(course_id: int, db: Database, actor: Actor, q: str = ''):
    return planning.course_overview(db, actor, course_id, q)


@router.get("/courses/{course_id}/progress")
def course_progress(course_id: int, db: Database, actor: Actor, scope: Scope = "all"):
    return results.course_progress(db, actor, course_id, scope)


@router.get("/courses/{course_id}/progress.csv")
def course_progress_csv(course_id: int, db: Database, actor: Actor, scope: Scope = "all"):
    return results.export_course_progress(db, actor, course_id, scope)


@router.put("/courses/{course_id}")
def save_course(course_id: int, body: CourseUpdate, db: Database, actor: Actor):
    return planning.update_course(db, actor, course_id, body)


@router.delete("/courses/{course_id}", status_code=204, response_class=Response)
def delete_course(course_id: int, db: Database, actor: Actor):
    planning.delete_empty_course(db, actor, course_id)


@router.post("/courses/{course_id}/members")
def member(course_id: int, body: MemberInput, db: Database, actor: Actor):
    return planning.update_member(db, actor, course_id, body)


@router.post("/courses/{course_id}/announcement")
def publish_announcement(course_id: int, body: TextInput, db: Database, actor: Actor):
    return planning.announcement(db, actor, course_id, body.text)


@router.post("/courses/{course_id}/archive")
def archive(course_id: int, body: ArchiveInput, db: Database, actor: Actor):
    return planning.archive_course(db, actor, course_id, body.reason)


@router.post("/courses/{course_id}/requests")
def submit_request(course_id: int, body: RequestInput, db: Database, actor: Actor):
    return planning.create_request(db, actor, course_id, body)


@router.put("/courses/{course_id}/requests/{request_id}")
def review_request(course_id: int, request_id: int, body: DecisionInput, db: Database, actor: Actor):
    return planning.decide_request(db, actor, course_id, request_id, body)


@router.post("/courses/{course_id}/tasks")
def create_task(course_id: int, body: TaskInput, db: Database, actor: Actor):
    return planning.save_task(db, actor, course_id, body)


@router.put("/courses/{course_id}/tasks/{task_id}")
def save_task(course_id: int, task_id: int, body: TaskInput, db: Database, actor: Actor):
    return planning.save_task(db, actor, course_id, body, task_id)


@router.get("/tasks/{task_id}")
def task(task_id: int, db: Database, actor: Actor):
    return results.task_detail(db, actor, task_id)


@router.delete("/tasks/{task_id}", status_code=204, response_class=Response)
def delete_draft_task(task_id: int, db: Database, actor: Actor):
    planning.delete_draft_task(db, actor, task_id)


@router.post("/tasks/{task_id}/publish")
def publish(task_id: int, db: Database, actor: Actor):
    return planning.publish_task(db, actor, task_id)


@router.put("/tasks/{task_id}/schedule")
def schedule(task_id: int, body: TaskSchedule, db: Database, actor: Actor):
    return planning.change_task(db, actor, task_id, body)


@router.post("/tasks/{task_id}/withdraw")
def withdraw(task_id: int, body: ArchiveInput, db: Database, actor: Actor):
    return planning.change_task(db, actor, task_id, reason=body.reason)


@router.put("/tasks/{task_id}/participants/{student_id}")
def participant(task_id: int, student_id: int, body: ParticipationInput, db: Database, actor: Actor):
    return planning.update_participation(db, actor, task_id, student_id, body)


@router.post("/tasks/{task_id}/meetings")
def schedule_meeting(task_id: int, body: MeetingInput, db: Database, actor: Actor):
    return sessions.save_meeting(db, actor, task_id, body)


@router.put("/tasks/{task_id}/meetings/{meeting_id}")
def reschedule_meeting(task_id: int, meeting_id: int, body: MeetingInput, db: Database, actor: Actor):
    return sessions.save_meeting(db, actor, task_id, body, meeting_id)


@router.post("/tasks/{task_id}/meetings/{meeting_id}/checkin")
def sign_in_meeting(task_id: int, meeting_id: int, body: CodeInput, db: Database, actor: Actor):
    return sessions.check_in(db, actor, task_id, meeting_id, body.code)


@router.put("/tasks/{task_id}/meetings/{meeting_id}/attendance/{student_id}")
def attendance(task_id: int, meeting_id: int, student_id: int, body: AttendanceInput, db: Database, actor: Actor):
    return sessions.update_attendance(db, actor, task_id, meeting_id, student_id, body)


@router.get("/quiz-bank/template.csv")
def quiz_import_template(actor: Actor):
    require_role(actor, Role.TEACHER)
    return results.download(results.csv_bytes([quiz_import.HEADERS]), "text/csv", "单选题导入模板.csv")


@router.post("/quiz-bank/import")
async def import_quiz_questions(
    request: Request, db: Database, actor: Actor,
    name: Annotated[str, Query(min_length=1, max_length=200)],
    target: Literal["draft", "bank"] = "draft",
):
    require_role(actor, Role.TEACHER)
    data = await uploaded_bytes(request, IMPORT_FILE_BYTES)
    questions = quiz_import.parse_questions(name, data)
    if target == "bank":
        return {"questions": sessions.import_bank_questions(db, actor, questions)}
    return {"questions": questions, "max_questions": QUIZ_MAX_QUESTIONS}


@router.get("/quiz-bank")
def quiz_bank(db: Database, actor: Actor):
    return sessions.bank_questions(db, actor)


@router.post("/quiz-bank")
def create_question(body: QuizQuestion, db: Database, actor: Actor):
    return sessions.save_bank_question(db, actor, body)


@router.put("/quiz-bank/{question_id}")
def update_question(question_id: int, body: QuizQuestion, db: Database, actor: Actor):
    return sessions.save_bank_question(db, actor, body, question_id)


@router.delete("/quiz-bank/{question_id}", status_code=204, response_class=Response)
def delete_quiz_question(question_id: int, db: Database, actor: Actor):
    sessions.delete_bank_question(db, actor, question_id)


@router.post("/tasks/{task_id}/quiz")
def quiz(task_id: int, body: QuizInput, db: Database, actor: Actor):
    return sessions.publish_quiz(db, actor, task_id, body)


@router.put("/tasks/{task_id}/quiz/answers")
def quiz_draft(task_id: int, body: Answers, db: Database, actor: Actor):
    return sessions.answer_quiz(db, actor, task_id, body, submit=False)


@router.post("/tasks/{task_id}/quiz/submit")
def quiz_submit(task_id: int, body: Answers, db: Database, actor: Actor):
    return sessions.answer_quiz(db, actor, task_id, body, submit=True)


@router.put("/tasks/{task_id}/journal")
def save_journal(task_id: int, body: JournalInput, db: Database, actor: Actor):
    return journal.save_journal(db, actor, task_id, body)


@router.get("/tasks/{task_id}/chart.svg")
def journal_chart(task_id: int, x: str, y: str, shape: Literal["scatter", "line"], db: Database, actor: Actor):
    return charts.save_chart(db, actor, x, y, shape, task_id=task_id)


@router.get("/versions/{version_id}/chart.svg")
def version_chart(version_id: int, x: str, y: str, shape: Literal["scatter", "line"], db: Database, actor: Actor):
    return charts.save_chart(db, actor, x, y, shape, version_id=version_id)


@router.get("/tasks/{task_id}/readings.csv")
def journal_csv(task_id: int, db: Database, actor: Actor):
    return results.export_readings(db, actor, task_id=task_id)


@router.put("/tasks/{task_id}/report")
def report(task_id: int, body: ReportDraft, db: Database, actor: Actor):
    return reports.save_report(db, actor, task_id, body)


@router.delete("/tasks/{task_id}/report")
def clear_report_draft(task_id: int, revision: Annotated[int, Query(ge=0)], db: Database, actor: Actor):
    return reports.clear_report_draft(db, actor, task_id, revision)


@router.get("/tasks/{task_id}/report/preview")
def preview(task_id: int, db: Database, actor: Actor):
    return reports.preview_report(db, actor, task_id)


@router.post("/tasks/{task_id}/report/submit")
def submit_report(task_id: int, body: SubmitInput, db: Database, actor: Actor):
    return reports.submit_report(db, actor, task_id, body)


@router.get("/versions/{version_id}")
def version(version_id: int, db: Database, actor: Actor):
    return reports.version_view(db, actor, version_id)


@router.post("/versions/{version_id}/review")
def review_start(version_id: int, db: Database, actor: Actor):
    return reports.start_review(db, actor, version_id)


@router.put("/versions/{version_id}/review")
def review_save(version_id: int, body: ReviewInput, db: Database, actor: Actor):
    return reports.save_review(db, actor, version_id, body)


@router.post("/versions/{version_id}/return")
def review_return(version_id: int, body: ReturnInput, db: Database, actor: Actor):
    return reports.return_report(db, actor, version_id, body)


@router.get("/versions/{version_id}/discussion")
def discussion(version_id: int, db: Database, actor: Actor):
    return reports.discussion(db, actor, version_id)


@router.post("/versions/{version_id}/discussion")
def new_message(version_id: int, body: DiscussionInput, db: Database, actor: Actor):
    return reports.post_message(db, actor, version_id, body)


@router.get("/versions/{version_id}/report.pdf")
def report_pdf(version_id: int, db: Database, actor: Actor):
    return results.export_pdf(db, actor, version_id)


@router.get("/versions/{version_id}/readings.csv")
def version_csv(version_id: int, db: Database, actor: Actor):
    return results.export_readings(db, actor, version_id=version_id)


@router.get("/tasks/{task_id}/progress")
def progress(task_id: int, db: Database, actor: Actor, scope: Scope = 'all'):
    return results.progress(db, actor, task_id, scope)


@router.get("/tasks/{task_id}/progress.csv")
def progress_csv(task_id: int, db: Database, actor: Actor, scope: Scope = 'all'):
    return results.export_progress(db, actor, task_id, scope)


@router.get("/notices")
def notices(db: Database, actor: Actor):
    return planning.notices(db, actor)


@router.put("/notices/{notice_id}")
def notice_read(notice_id: int, db: Database, actor: Actor):
    return planning.mark_read(db, actor, notice_id)


@router.get("/feedback")
def snippets(db: Database, actor: Actor):
    return reports.snippets(db, actor)


@router.post("/feedback")
def snippet_create(body: TextInput, db: Database, actor: Actor):
    return reports.save_snippet(db, actor, body.text)


@router.put("/feedback/{snippet_id}")
def snippet_update(snippet_id: int, body: TextInput, db: Database, actor: Actor):
    return reports.save_snippet(db, actor, body.text, snippet_id)



@router.delete("/feedback/{snippet_id}", status_code=204, response_class=Response)
def delete_feedback_snippet(snippet_id: int, db: Database, actor: Actor):
    reports.delete_snippet(db, actor, snippet_id)


@router.post("/tasks/{task_id}/materials")
async def material_upload(
    task_id: int, request: Request, db: Database, actor: Actor,
    name: Annotated[str, Query(min_length=1, max_length=200)], kind: Literal["task", "journal", "request", "report"],
):
    data = await uploaded_bytes(request, LAB_FILE_BYTES)
    return journal.upload_material(db, actor, task_id, name, data, kind)


@router.get("/materials/{material_id}")
def material_open(material_id: int, db: Database, actor: Actor, version_id: int | None = None):
    item = journal.open_material(db, actor, material_id, version_id)
    return results.download(item.content, item.mime, item.name, inline=item.mime.startswith("image/"))


@router.delete("/materials/{material_id}", status_code=204, response_class=Response)
def remove_personal_material(material_id: int, db: Database, actor: Actor):
    journal.remove_personal_material(db, actor, material_id)


@router.get("/imports/template")
def import_template(category: Category, actor: Actor):
    from ..accounts.models import Role
    from .access import require_role

    require_role(actor, Role.ADMIN)
    return results.download(results.csv_bytes([imports.template_fields(category)]), "text/csv", f"{imports.CATEGORY_LABELS[category]}导入模板.csv")


@router.get("/imports")
def import_history(db: Database, actor: Actor, summary: bool = False, before: int | None = None):
    return imports.history(db, actor, summary=summary, before=before)


@router.get("/imports/{batch_id}")
def import_batch(batch_id: int, db: Database, actor: Actor):
    return imports.batch_view(imports.lookup(db, actor, batch_id))


@router.post("/imports")
async def import_preview(
    request: Request, db: Database, actor: Actor, category: Category,
    term: Annotated[str, Query(min_length=1, max_length=32)],
    name: Annotated[str, Query(min_length=1, max_length=200)],
):
    data = await uploaded_bytes(request, IMPORT_FILE_BYTES)
    if not term.strip():
        raise HTTPException(422, detail={"code": "INVALID_INPUT"})
    return imports.preview(db, actor, category, term.strip(), name, data)


@router.post("/imports/{batch_id}/confirm")
def import_confirm(batch_id: int, request: Request, db: Database, actor: Actor):
    return imports.confirm(db, actor, batch_id, request)


@router.delete("/imports/{batch_id}", status_code=204, response_class=Response)
def discard_import_preview(batch_id: int, db: Database, actor: Actor):
    imports.discard_preview(db, actor, batch_id)


@router.get("/imports/{batch_id}/errors.csv")
def import_errors(batch_id: int, db: Database, actor: Actor):
    batch = imports.lookup(db, actor, batch_id)
    rows = [["行号", "字段", "问题"]]
    for row in batch.preview["rows"]:
        rows.extend([row["row"], imports.field_label(error["field"]), error["message"]] for error in row["errors"])
    return results.download(results.csv_bytes(rows), "text/csv", "导入错误.csv")
