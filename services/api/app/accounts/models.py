from datetime import datetime
from enum import Enum

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


PERSONNEL_ID_LIMIT = 64
LOGIN_NAME_LIMIT = 64
PHONE_NUMBER_LIMIT = 16
DISPLAY_NAME_LIMIT = 100
ROLE_CODE_LIMIT = 16
CHANGE_ACTION_LIMIT = 24
CHANGE_REASON_LIMIT = 300
TOKEN_HASH_LENGTH = 64


class Role(str, Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    personnel_id: Mapped[str] = mapped_column(String(PERSONNEL_ID_LIMIT), unique=True)
    login_name: Mapped[str] = mapped_column(String(LOGIN_NAME_LIMIT), unique=True)
    display_name: Mapped[str] = mapped_column(String(DISPLAY_NAME_LIMIT))
    contact: Mapped[str] = mapped_column(String(120), default="", server_default="")
    phone_number: Mapped[str] = mapped_column(String(PHONE_NUMBER_LIMIT), default='', server_default='')
    password_hash: Mapped[str] = mapped_column(String(255))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    roles: Mapped[list["AccountRole"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class AccountRole(Base):
    __tablename__ = "account_roles"
    __table_args__ = (Index("ix_account_roles_role", "role"),)

    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(ROLE_CODE_LIMIT), primary_key=True)


class AccountSession(Base):
    __tablename__ = "account_sessions"

    token_hash: Mapped[str] = mapped_column(String(TOKEN_HASH_LENGTH, collation="utf8mb4_bin"), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class AccountChange(Base):
    __tablename__ = "account_changes"
    __table_args__ = (Index("ix_account_changes_account_id", "account_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    actor_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    actor_login: Mapped[str] = mapped_column(String(LOGIN_NAME_LIMIT))
    action: Mapped[str] = mapped_column(String(CHANGE_ACTION_LIMIT))
    before_state: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    after_state: Mapped[dict] = mapped_column(JSON)
    reason: Mapped[str] = mapped_column(String(CHANGE_REASON_LIMIT))
    occurred_at: Mapped[datetime] = mapped_column(DateTime)
