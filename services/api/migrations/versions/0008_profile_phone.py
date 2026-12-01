"""Store an optional telephone number in the user's personal profile."""

from alembic import op
import sqlalchemy as sa


revision = "0008_profile_phone"
down_revision = "0007_quiz_bank"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("accounts", sa.Column("phone_number", sa.String(16), nullable=False, server_default=""))


def downgrade():
    op.drop_column("accounts", "phone_number")
