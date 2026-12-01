from collections.abc import Iterator
from functools import lru_cache

from fastapi import HTTPException, status
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from .settings import database_url


class Base(DeclarativeBase):
    pass


@lru_cache
def engine():
    return create_engine(database_url(), pool_pre_ping=True, isolation_level="READ COMMITTED")


def get_database() -> Iterator[Session]:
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
