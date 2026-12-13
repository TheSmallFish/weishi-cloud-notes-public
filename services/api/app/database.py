from collections.abc import AsyncIterator, Iterator
from functools import lru_cache
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session

from .settings import DB_POOL_SIZE, database_url


MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"


class Base(DeclarativeBase):
    pass


@lru_cache
def engine():
    return create_engine(
        database_url(), pool_pre_ping=True, isolation_level="READ COMMITTED",
        pool_size=DB_POOL_SIZE, max_overflow=0,
    )


def verify_database_schema() -> None:
    migrations = ScriptDirectory(str(MIGRATIONS_DIR))
    required = set(migrations.get_heads())
    try:
        with engine().connect() as connection:
            applied = set(MigrationContext.configure(connection).get_current_heads())
    except (KeyError, ValueError):
        raise RuntimeError("MySQL 连接配置缺失或无效。请检查 .env 中的 WEISHI_DB_* 配置。") from None
    except SQLAlchemyError:
        raise RuntimeError("无法读取 MySQL 迁移版本。请检查 MySQL 服务、连接配置和数据库读取权限。") from None

    if applied == required:
        return

    current = ", ".join(sorted(applied)) or "未初始化"
    target = ", ".join(sorted(required))
    mismatch = f"MySQL 迁移版本为 {current}，当前代码需要 {target}。"
    known = {revision.revision for revision in migrations.walk_revisions()}
    if not applied.issubset(known):
        raise RuntimeError(f"{mismatch} 请核对连接的数据库与部署代码是否属于同一版本。")
    raise RuntimeError(f"{mismatch} 请在 services/api 下运行 python -m alembic upgrade head，再启动服务。")


async def database_slot(request: Request) -> AsyncIterator[None]:
    # Wait asynchronously so that requests holding a connection can finish
    # their synchronous work and release it even when all slots are taken.
    async with request.app.state.database_slots:
        yield


def get_database(
    _slot: None = Depends(database_slot, scope="function"),
) -> Iterator[Session]:
    try:
        connection = engine()
    except KeyError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail={"code": "DATABASE_UNAVAILABLE"}
        ) from None
    with Session(connection, expire_on_commit=False) as database:
        try:
            yield database
            database.commit()
        except Exception:
            database.rollback()
            raise
