"""Allow the configured 20 MiB attachment size."""

from alembic import op
from sqlalchemy import text
from sqlalchemy.dialects.mysql import LONGBLOB, MEDIUMBLOB


revision = "0010_material_large_files"
down_revision = "0009_account_deletion"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("lab_materials", "content", existing_type=MEDIUMBLOB(), type_=LONGBLOB(),
                    existing_nullable=False)


def downgrade():
    if op.get_bind().scalar(text("SELECT 1 FROM lab_materials WHERE OCTET_LENGTH(content) > 16777215 LIMIT 1")):
        raise RuntimeError("附件超出旧字段容量，请先导出并清理超限文件再降级。")
    op.alter_column("lab_materials", "content", existing_type=LONGBLOB(), type_=MEDIUMBLOB(),
                    existing_nullable=False)
