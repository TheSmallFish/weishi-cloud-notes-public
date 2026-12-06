from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class Template(Base):
    __tablename__ = "lab_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    detail: Mapped[str] = mapped_column(Text)
    definition: Mapped[dict] = mapped_column(JSON)
    maintainer_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class Task(Base):
    __tablename__ = "lab_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    detail: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16))
    due_at: Mapped[datetime] = mapped_column(DateTime)
    definition: Mapped[dict] = mapped_column(JSON)
    selected_students: Mapped[list | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Participation(Base):
    __tablename__ = "lab_participation"

    task_id: Mapped[int] = mapped_column(ForeignKey("lab_tasks.id"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime)
    extension_at: Mapped[datetime | None] = mapped_column(DateTime)
    exempt: Mapped[bool] = mapped_column(Boolean)


class ClassMeeting(Base):
    __tablename__ = "lab_meetings"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("lab_tasks.id"), index=True)
    label: Mapped[str] = mapped_column(String(120))
    place: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(16))
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    opens_at: Mapped[datetime] = mapped_column(DateTime)
    closes_at: Mapped[datetime] = mapped_column(DateTime)
    code: Mapped[str] = mapped_column(String(16))
    students: Mapped[list | None] = mapped_column(JSON(none_as_null=True))


class Checkin(Base):
    __tablename__ = "lab_checkins"

    meeting_id: Mapped[int] = mapped_column(ForeignKey("lab_meetings.id"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    actor_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))


class StudentRequest(Base):
    __tablename__ = "lab_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    task_id: Mapped[int | None] = mapped_column(ForeignKey("lab_tasks.id"))
    meeting_id: Mapped[int | None] = mapped_column(ForeignKey("lab_meetings.id"))
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("lab_materials.id", name="fk_lab_requests_evidence", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16))
    decision: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    approval_effect: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class QuizBankQuestion(Base):
    __tablename__ = "lab_quiz_bank"

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    content: Mapped[dict] = mapped_column(JSON)


class Quiz(Base):
    __tablename__ = "lab_quizzes"

    task_id: Mapped[int] = mapped_column(ForeignKey("lab_tasks.id"), primary_key=True)
    questions: Mapped[list] = mapped_column(JSON)
    opens_at: Mapped[datetime] = mapped_column(DateTime)
    closes_at: Mapped[datetime] = mapped_column(DateTime)
    reveal: Mapped[str] = mapped_column(String(16))


class QuizAttempt(Base):
    __tablename__ = "lab_quiz_attempts"

    task_id: Mapped[int] = mapped_column(ForeignKey("lab_quizzes.task_id"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    answers: Mapped[dict] = mapped_column(JSON)
    score: Mapped[float | None] = mapped_column(Float)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)


class Journal(Base):
    __tablename__ = "lab_journals"

    task_id: Mapped[int] = mapped_column(ForeignKey("lab_tasks.id"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    revision: Mapped[int] = mapped_column()
    rows: Mapped[list] = mapped_column(JSON)
    steps: Mapped[list] = mapped_column(JSON)
    notes: Mapped[str] = mapped_column(Text)
    saved_at: Mapped[datetime] = mapped_column(DateTime)


class Material(Base):
    __tablename__ = "lab_materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("lab_tasks.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(200))
    mime: Mapped[str] = mapped_column(String(64))
    content: Mapped[bytes] = mapped_column(LONGBLOB())
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Report(Base):
    __tablename__ = "lab_reports"
    __table_args__ = (UniqueConstraint("task_id", "student_id", name="uq_lab_report_owner"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("lab_tasks.id"))
    student_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    draft_revision: Mapped[int] = mapped_column()
    draft: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(16))
    active_number: Mapped[int] = mapped_column()
    return_due: Mapped[datetime | None] = mapped_column(DateTime)
    return_note: Mapped[str | None] = mapped_column(Text)


class ReportVersion(Base):
    __tablename__ = "lab_report_versions"
    __table_args__ = (UniqueConstraint("report_id", "number", name="uq_lab_report_number"), UniqueConstraint("report_id", "request_key", name="uq_lab_report_receipt"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("lab_reports.id"))
    number: Mapped[int] = mapped_column()
    request_key: Mapped[str] = mapped_column(String(36))
    snapshot: Mapped[dict] = mapped_column(JSON)
    submitted_at: Mapped[datetime] = mapped_column(DateTime)


class Review(Base):
    __tablename__ = "lab_reviews"

    version_id: Mapped[int] = mapped_column(ForeignKey("lab_report_versions.id"), primary_key=True)
    marks: Mapped[dict] = mapped_column(JSON)
    feedback: Mapped[str] = mapped_column(Text)
    score: Mapped[float | None] = mapped_column(Float)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    edited_at: Mapped[datetime] = mapped_column(DateTime)
    request_key: Mapped[str | None] = mapped_column(String(36))


class Discussion(Base):
    __tablename__ = "lab_discussions"
    __table_args__ = (UniqueConstraint("version_id", "author_id", "request_key", name="uq_lab_discussion_request"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("lab_report_versions.id"))
    author_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    request_key: Mapped[str] = mapped_column(String(36))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Notice(Base):
    __tablename__ = "lab_notices"

    id: Mapped[int] = mapped_column(primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    task_id: Mapped[int | None] = mapped_column(ForeignKey("lab_tasks.id"))
    version_id: Mapped[int | None] = mapped_column(ForeignKey("lab_report_versions.id"))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    read_at: Mapped[datetime | None] = mapped_column(DateTime)


class TeachingEvent(Base):
    __tablename__ = "lab_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("lab_tasks.id"))
    actor_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    kind: Mapped[str] = mapped_column(String(24))
    public: Mapped[bool] = mapped_column(Boolean)
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class FeedbackSnippet(Base):
    __tablename__ = "lab_feedback_snippets"

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    text: Mapped[str] = mapped_column(Text)


class ImportBatch(Base):
    __tablename__ = "lab_import_batches"

    id: Mapped[int] = mapped_column(primary_key=True)
    operator_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    category: Mapped[str] = mapped_column(String(16))
    term: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    rows: Mapped[list] = mapped_column(JSON)
    preview: Mapped[dict] = mapped_column(JSON)
    fingerprint: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
