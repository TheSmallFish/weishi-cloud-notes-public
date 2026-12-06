"""Track the teaching changes made by an approved request."""

import sqlalchemy as sa
from alembic import op


revision = "0011_request_effects"
down_revision = "0010_material_large_files"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("lab_requests", sa.Column("approval_effect", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("lab_requests", "approval_effect")
