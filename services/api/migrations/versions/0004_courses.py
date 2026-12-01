"""Create teacher-owned courses and student memberships."""

from alembic import op
import sqlalchemy as sa


revision = "0004_courses"
down_revision = "0003_account_changes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("term", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("join_mode", sa.String(12), nullable=False),
        sa.Column("join_code", sa.String(16), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("teacher_id", "request_key", name="uq_course_creation"),
        sa.UniqueConstraint("join_code", name="uq_course_join_code"),
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "course_members",
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id"), primary_key=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id"), primary_key=True),
        sa.Column("joined_at", sa.DateTime(), nullable=False),
        mysql_charset="utf8mb4",
    )


def downgrade() -> None:
    op.drop_table("course_members")
    op.drop_table("courses")
