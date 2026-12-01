"""Link optional proof to laboratory attendance requests."""

from alembic import op
import sqlalchemy as sa


revision = "0006_request_evidence"
down_revision = "0005_lab_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("lab_requests", sa.Column("evidence_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_lab_requests_evidence", "lab_requests", "lab_materials", ["evidence_id"], ["id"], ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_lab_requests_evidence", "lab_requests", type_="foreignkey")
    op.drop_column("lab_requests", "evidence_id")
