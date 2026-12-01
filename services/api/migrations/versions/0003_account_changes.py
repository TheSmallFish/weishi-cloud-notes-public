"""Record individual personnel maintenance operations."""

from alembic import op
import sqlalchemy as sa


revision = "0003_account_changes"
down_revision = "0002_login_name"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_account_roles_role", "account_roles", ["role"])
    op.create_table(
        "account_changes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("actor_login", sa.String(64), nullable=False),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("before_state", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("after_state", sa.JSON(), nullable=False),
        sa.Column("reason", sa.String(300), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_account_changes_account_id", "account_changes", ["account_id", "id"])


def downgrade() -> None:
    op.drop_table("account_changes")
    op.drop_index("ix_account_roles_role", table_name="account_roles")
