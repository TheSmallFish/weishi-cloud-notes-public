"""Add laboratory teaching, capture, review and data management tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import MEDIUMBLOB


revision = "0005_lab_workflow"
down_revision = "0004_courses"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("courses", sa.Column("archived_at", sa.DateTime(), nullable=True))
    op.add_column("courses", sa.Column("institution_code", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_course_term_code", "courses", ["term", "institution_code"])
    op.add_column("course_members", sa.Column("left_at", sa.DateTime(), nullable=True))
    op.add_column("course_members", sa.Column("source", sa.String(16), server_default="self", nullable=False))
    op.add_column("accounts", sa.Column("contact", sa.String(120), server_default="", nullable=False))
    op.create_table(
        "lab_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("maintainer_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("due_at", sa.DateTime(), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("selected_students", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_lab_tasks_course_id", "lab_tasks", ["course_id"])
    op.create_table(
        "lab_participation",
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("accounts.id"), primary_key=True),
        sa.Column("assigned_at", sa.DateTime(), nullable=False),
        sa.Column("extension_at", sa.DateTime(), nullable=True),
        sa.Column("exempt", sa.Boolean(), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_meetings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("place", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("opens_at", sa.DateTime(), nullable=False),
        sa.Column("closes_at", sa.DateTime(), nullable=False),
        sa.Column("code", sa.String(16), nullable=False),
        sa.Column("students", sa.JSON(none_as_null=True), nullable=True),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_lab_meetings_task_id", "lab_meetings", ["task_id"])
    op.create_table(
        "lab_checkins",
        sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("lab_meetings.id"), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("accounts.id"), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), nullable=True),
        sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("lab_meetings.id"), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("decision", sa.Text(), nullable=True),
        sa.Column("decided_by", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_lab_requests_course_id", "lab_requests", ["course_id"])
    op.create_table(
        "lab_quizzes",
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), primary_key=True),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column("opens_at", sa.DateTime(), nullable=False),
        sa.Column("closes_at", sa.DateTime(), nullable=False),
        sa.Column("reveal", sa.String(16), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_quiz_attempts",
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_quizzes.task_id"), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("accounts.id"), primary_key=True),
        sa.Column("answers", sa.JSON(), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(), nullable=True),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_journals",
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("accounts.id"), primary_key=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("rows", sa.JSON(), nullable=False),
        sa.Column("steps", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("saved_at", sa.DateTime(), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_materials",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), nullable=False),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("mime", sa.String(64), nullable=False),
        sa.Column("content", MEDIUMBLOB(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_lab_materials_task_id", "lab_materials", ["task_id"])
    op.create_table(
        "lab_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("draft_revision", sa.Integer(), nullable=False),
        sa.Column("draft", sa.JSON(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("active_number", sa.Integer(), nullable=False),
        sa.Column("return_due", sa.DateTime(), nullable=True),
        sa.Column("return_note", sa.Text(), nullable=True),
        sa.UniqueConstraint("task_id", "student_id", name="uq_lab_report_owner"),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_report_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("report_id", sa.Integer(), sa.ForeignKey("lab_reports.id"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("report_id", "number", name="uq_lab_report_number"),
        sa.UniqueConstraint("report_id", "request_key", name="uq_lab_report_receipt"),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_reviews",
        sa.Column("version_id", sa.Integer(), sa.ForeignKey("lab_report_versions.id"), primary_key=True),
        sa.Column("marks", sa.JSON(), nullable=False),
        sa.Column("feedback", sa.Text(), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("edited_at", sa.DateTime(), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=True),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_discussions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version_id", sa.Integer(), sa.ForeignKey("lab_report_versions.id"), nullable=False),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("version_id", "author_id", "request_key", name="uq_lab_discussion_request"),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "lab_notices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recipient_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id"), nullable=False),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), nullable=True),
        sa.Column("version_id", sa.Integer(), sa.ForeignKey("lab_report_versions.id"), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=True),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_lab_notices_recipient_id", "lab_notices", ["recipient_id"])
    op.create_table(
        "lab_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id"), nullable=False),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("lab_tasks.id"), nullable=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("public", sa.Boolean(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_lab_events_course_id", "lab_events", ["course_id"])
    op.create_table(
        "lab_feedback_snippets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_lab_feedback_snippets_teacher_id", "lab_feedback_snippets", ["teacher_id"])
    op.create_table(
        "lab_import_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("operator_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("term", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("rows", sa.JSON(), nullable=False),
        sa.Column("preview", sa.JSON(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_lab_import_batches_operator_id", "lab_import_batches", ["operator_id"])


def downgrade() -> None:
    op.drop_table("lab_import_batches")
    op.drop_table("lab_feedback_snippets")
    op.drop_table("lab_events")
    op.drop_table("lab_notices")
    op.drop_table("lab_discussions")
    op.drop_table("lab_reviews")
    op.drop_table("lab_report_versions")
    op.drop_table("lab_reports")
    op.drop_table("lab_materials")
    op.drop_table("lab_journals")
    op.drop_table("lab_quiz_attempts")
    op.drop_table("lab_quizzes")
    op.drop_table("lab_requests")
    op.drop_table("lab_checkins")
    op.drop_table("lab_meetings")
    op.drop_table("lab_participation")
    op.drop_table("lab_tasks")
    op.drop_table("lab_templates")
    op.drop_column("accounts", "contact")
    op.drop_column("course_members", "source")
    op.drop_column("course_members", "left_at")
    op.drop_constraint("uq_course_term_code", "courses", type_="unique")
    op.drop_column("courses", "institution_code")
    op.drop_column("courses", "archived_at")
