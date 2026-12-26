from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import select

from ..accounts.models import Account, Role
from ..accounts.router import Database, read_session, require_token, session_error
from ..accounts.service import AccountError, authenticated_account
from . import service
from .models import COURSE_NAME_LIMIT
from .schemas import CodeInput, CoursePage, CourseView, CourseWorkspace, JoinPreview, NewCourse


router = APIRouter(prefix="/api/courses", tags=["课程与选课"])
MAX_REQUESTED_PAGE_SIZE = 30


def require_role(database: Database, request: Request, role: Role, *, mutation: bool = False) -> Account:
    token, _ = read_session(request, mutation=mutation)
    try:
        account = authenticated_account(database, require_token(token))
        if mutation:
            database.execute(select(Account.id).where(Account.id == account.id).with_for_update())
            database.expire(account, ["roles", "enabled"])
            account = authenticated_account(database, require_token(token))
    except AccountError as error:
        raise session_error(error) from error
    if account.must_change_password:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "PASSWORD_CHANGE_REQUIRED"})
    if not any(link.role == role for link in account.roles):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "COURSE_FORBIDDEN"})
    return account


@router.get("", response_model=CourseWorkspace, response_model_exclude_none=True)
def get_workspace(
    request: Request, database: Database, role: Literal["student", "teacher"],
    q: Annotated[str, Query(max_length=COURSE_NAME_LIMIT)] = "",
):
    actor = require_role(database, request, Role(role))
    if role == Role.TEACHER:
        return service.teacher_workspace(database, actor)
    return service.student_workspace(database, actor, q.strip())


@router.get("/page", response_model=CoursePage, response_model_exclude_none=True)
def course_page(
    request: Request, database: Database, role: Literal["student", "teacher"],
    section: Literal["active", "history", "enrol"],
    page: Annotated[int, Query(ge=1)] = 1,
    q: Annotated[str, Query(max_length=COURSE_NAME_LIMIT)] = "",
    page_size: Annotated[int | None, Query(ge=1, le=MAX_REQUESTED_PAGE_SIZE)] = None,
):
    actor = require_role(database, request, Role(role))
    if role == Role.TEACHER and section == "enrol":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "COURSE_FORBIDDEN"})
    return service.course_page(database, actor, Role(role), section, page, q.strip(), page_size=page_size)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=CourseView, response_model_exclude_none=True)
def create_course(body: NewCourse, request: Request, database: Database):
    return service.create_course(database, require_role(database, request, Role.TEACHER, mutation=True), body)


@router.post("/join-code/preview", response_model=JoinPreview, response_model_exclude_none=True)
def preview_code(body: CodeInput, request: Request, database: Database):
    student = require_role(database, request, Role.STUDENT, mutation=False)
    return service.preview_join(database, student, None, body)


@router.post("/{course_id}/join/preview", response_model=JoinPreview, response_model_exclude_none=True)
def preview_open(course_id: int, request: Request, database: Database):
    student = require_role(database, request, Role.STUDENT, mutation=False)
    return service.preview_join(database, student, course_id, None)


ConflictKey = Annotated[str | None, Query(pattern=r"^[0-9a-f]{64}$")]


@router.post("/join-code", response_model=CourseView, response_model_exclude_none=True)
def join_by_code(body: CodeInput, request: Request, database: Database, conflict_key: ConflictKey = None):
    student = require_role(database, request, Role.STUDENT, mutation=True)
    return service.join_course(database, student, None, body, conflict_key)


@router.post("/{course_id}/join", response_model=CourseView, response_model_exclude_none=True)
def join_open(course_id: int, request: Request, database: Database, conflict_key: ConflictKey = None):
    student = require_role(database, request, Role.STUDENT, mutation=True)
    return service.join_course(database, student, course_id, None, conflict_key)
