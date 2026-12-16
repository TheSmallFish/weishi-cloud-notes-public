from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from .models import COURSE_NAME_LIMIT, DESCRIPTION_LIMIT, JOIN_CODE_LIMIT, TERM_LIMIT, JoinMode


class NewCourse(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=COURSE_NAME_LIMIT)]
    term: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TERM_LIMIT)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=DESCRIPTION_LIMIT)] = ""
    join_mode: JoinMode
    request_key: UUID


class CodeInput(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=JOIN_CODE_LIMIT)]


class CourseView(BaseModel):
    id: int
    name: str
    term: str
    description: str
    teacher_name: str
    join_mode: JoinMode
    join_code: str | None = None
    joined: bool = False
    archived: bool = False
    historical: bool = False
    can_delete: bool = False
    member_count: int | None = None


class CourseConflict(BaseModel):
    course_name: str
    course_starts_at: datetime
    enrolled_starts_at: datetime


class JoinPreview(BaseModel):
    course: CourseView
    scheduled_count: int
    conflicts: list[CourseConflict]
    conflict_count: int
    conflict_key: str | None = None


class CourseWorkspace(BaseModel):
    mine: list[CourseView]
    available: list[CourseView]


class CoursePage(BaseModel):
    items: list[CourseView]
    page: int
    pages: int
    total: int
