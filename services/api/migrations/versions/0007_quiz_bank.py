"""Store reusable single-choice questions separately from published quizzes."""

from alembic import op
import sqlalchemy as sa


revision = "0007_quiz_bank"
down_revision = "0006_request_evidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lab_quiz_bank",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
    )
    op.create_index("ix_lab_quiz_bank_teacher_id", "lab_quiz_bank", ["teacher_id"])


def downgrade() -> None:
    op.drop_table("lab_quiz_bank")
