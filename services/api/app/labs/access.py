from datetime import datetime, timezone

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..accounts.models import Account, Role
from ..accounts.router import read_session, require_token, session_error
from ..accounts.service import AccountError, authenticated_account, utc_now as account_time
from ..courses.models import Course, CourseMember
from .models import Participation, Report, Task


def fail(code: str, status: int = 409, **detail) -> None:
    raise HTTPException(status_code=status, detail={"code": code, **detail})


def utc_now() -> datetime:
    return account_time().replace(microsecond=0)


def utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)


def timestamp(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat(timespec="seconds") if value is not None else None


def effective_deadline(task: Task, assignment: Participation | None = None, report: Report | None = None) -> datetime:
    if report is not None and report.state == "returned" and report.return_due is not None:
        return report.return_due
    return (assignment.extension_at if assignment is not None else None) or task.due_at


def actor_of(request: Request, db: Session) -> Account:
    token, _ = read_session(request, mutation=request.method not in ("GET", "HEAD"))
    try:
        actor = authenticated_account(db, require_token(token))
    except AccountError as error:
        raise session_error(error) from error
    if actor.must_change_password:
        fail("PASSWORD_CHANGE_REQUIRED", 403)
    return actor


def has_role(actor: Account, role: Role) -> bool:
    return any(link.role == role for link in actor.roles)


def require_role(actor: Account, role: Role) -> None:
    if not has_role(actor, role):
        fail("FORBIDDEN", 403)


def course_scope(db: Session, actor: Account, course_id: int, *, lock: bool = False, teacher: bool = False):
    query = select(Course).where(Course.id == course_id)
    course = db.scalar(query.with_for_update() if lock else query)
    if course is None:
        fail("COURSE_NOT_FOUND", 404)
    if course.teacher_id == actor.id and has_role(actor, Role.TEACHER):
        return course, True, None
    if not teacher and has_role(actor, Role.STUDENT):
        membership = db.get(CourseMember, (actor.id, course_id))
        if membership is not None:
            return course, False, membership
    fail("FORBIDDEN", 403)


def active_course(course: Course) -> None:
    if course.archived_at is not None:
        fail("COURSE_ARCHIVED")


def active_member(membership: CourseMember | None) -> None:
    if membership is None or membership.left_at is not None:
        fail("PARTICIPATION_CLOSED", 403)


def task_scope(db: Session, actor: Account, task_id: int, *, lock: bool = False, teacher: bool = False):
    task = db.get(Task, task_id)
    if task is None:
        fail("TASK_NOT_FOUND", 404)
    course, instructor, member = course_scope(db, actor, task.course_id, lock=lock, teacher=teacher)
    if lock:
        task = db.get(Task, task_id, populate_existing=True, with_for_update=True)
        if task is None:
            fail("TASK_NOT_FOUND", 404)
    assignment = None
    if not instructor:
        assignment = db.get(Participation, (task_id, actor.id))
        if task.status == "draft" or assignment is None:
            fail("FORBIDDEN", 403)
    return task, course, instructor, member, assignment


def student_task(db: Session, actor: Account, task_id: int, *, lock: bool = False):
    task, course, instructor, member, assignment = task_scope(db, actor, task_id, lock=lock)
    if instructor:
        fail("FORBIDDEN", 403)
    return task, course, member, assignment


def writable_task(task: Task, course: Course, member: CourseMember) -> None:
    active_course(course)
    active_member(member)
    if task.status != "published":
        fail("PARTICIPATION_CLOSED")


def find_report(db, task_id, student_id):
    return db.scalar(select(Report).where(Report.task_id == task_id, Report.student_id == student_id))


def writable_report(task: Task, course: Course, member: CourseMember, assignment: Participation,
                    report: Report | None) -> None:
    writable_task(task, course, member)
    if assignment.exempt:
        fail("PARTICIPATION_CLOSED")
    if report is not None and report.state not in ("draft", "submitted", "returned"):
        fail("REPORT_LOCKED")
