"""Separate the login name from the institutional personnel ID."""

from alembic import op
import sqlalchemy as sa


revision = "0002_login_name"
down_revision = "0001_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("login_name", sa.String(64), nullable=True))
    op.execute("UPDATE accounts SET login_name = personnel_id WHERE login_name IS NULL")
    op.alter_column("accounts", "login_name", existing_type=sa.String(64), nullable=False)
    op.create_unique_constraint("uq_accounts_login_name", "accounts", ["login_name"])


def downgrade() -> None:
    op.drop_constraint("uq_accounts_login_name", "accounts", type_="unique")
    op.drop_column("accounts", "login_name")
