"""Keep deleted accounts available for history and explicit restoration."""

from alembic import op
import sqlalchemy as sa


revision = "0009_account_deletion"
down_revision = "0008_profile_phone"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("accounts", sa.Column("deleted_at", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("accounts", "deleted_at")
