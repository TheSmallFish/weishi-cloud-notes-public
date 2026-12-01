from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


COURSE_NAME_LIMIT = 120
TERM_LIMIT = 32
DESCRIPTION_LIMIT = 1000
MODE_LIMIT = 12
JOIN_CODE_LIMIT = 16
REQUEST_KEY_LENGTH = 36


class JoinMode(str, Enum):
    OPEN = "open"
    CODE = "code"
    CLOSED = "closed"


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint("teacher_id", "request_key", name="uq_course_creation"),
        UniqueConstraint("term", "institution_code", name="uq_course_term_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    request_key: Mapped[str] = mapped_column(String(REQUEST_KEY_LENGTH))
    name: Mapped[str] = mapped_column(String(COURSE_NAME_LIMIT))
    term: Mapped[str] = mapped_column(String(TERM_LIMIT))
    description: Mapped[str] = mapped_column(Text)
    join_mode: Mapped[str] = mapped_column(String(MODE_LIMIT))
    join_code: Mapped[str | None] = mapped_column(String(JOIN_CODE_LIMIT), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)
    institution_code: Mapped[str | None] = mapped_column(String(64))


class CourseMember(Base):
    __tablename__ = "course_members"

    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), primary_key=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime)
    left_at: Mapped[datetime | None] = mapped_column(DateTime)
    source: Mapped[str] = mapped_column(String(16), default="self", server_default="self")
