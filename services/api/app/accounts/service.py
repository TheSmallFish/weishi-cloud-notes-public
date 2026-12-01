import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from enum import Enum

from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..settings import PASSWORD_MIN_LENGTH, SESSION_TTL_MINUTES
from .demo_config import demo_password
from .models import Account, AccountSession


TOKEN_BYTES = 32
password_hash = PasswordHash.recommended()
dummy_password_hash = password_hash.hash(secrets.token_urlsafe(TOKEN_BYTES))


class ErrorCode(str, Enum):
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    ACCOUNT_DISABLED = "ACCOUNT_DISABLED"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    PASSWORD_TOO_SHORT = "PASSWORD_TOO_SHORT"
    PASSWORD_UNCHANGED = "PASSWORD_UNCHANGED"


class AccountError(Exception):
    def __init__(self, code: ErrorCode):
        self.code = code
        super().__init__(code.value)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_session(database: Session, account: Account) -> str:
    token = secrets.token_urlsafe(TOKEN_BYTES)
    database.add(AccountSession(
        token_hash=digest(token),
        account_id=account.id,
        expires_at=utc_now() + timedelta(minutes=SESSION_TTL_MINUTES),
    ))
    return token


def login(database: Session, login_name: str, password: str) -> tuple[Account, str]:
    account = database.scalar(select(Account).where(Account.login_name == login_name, Account.deleted_at.is_(None)).with_for_update())
    stored_hash = account.password_hash if account else dummy_password_hash
    if not password_hash.verify(password, stored_hash) or account is None:
        raise AccountError(ErrorCode.INVALID_CREDENTIALS)
    if not account.enabled:
        raise AccountError(ErrorCode.ACCOUNT_DISABLED)
    # Remove expired records for the signing-in account without disturbing other devices.
    database.execute(delete(AccountSession).where(
        AccountSession.account_id == account.id, AccountSession.expires_at <= utc_now()
    ))
    return account, issue_session(database, account)


def authenticated_account(database: Session, token: str) -> Account:
    account = database.scalar(
        select(Account)
        .join(AccountSession)
        .where(Account.deleted_at.is_(None))
        .where(AccountSession.token_hash == digest(token), AccountSession.expires_at > utc_now())
    )
    if account is None or not account.enabled:
        raise AccountError(ErrorCode.SESSION_EXPIRED)
    return account


def change_password(database: Session, token: str, current: str | None, new: str) -> tuple[Account, str]:
    session_hash = digest(token)
    account_id = database.scalar(select(AccountSession.account_id).where(AccountSession.token_hash == session_hash))
    if account_id is None:
        raise AccountError(ErrorCode.SESSION_EXPIRED)
    account = database.scalar(select(Account).where(Account.id == account_id).with_for_update())
    active_session = database.scalar(select(AccountSession).where(
        AccountSession.token_hash == session_hash, AccountSession.expires_at > utc_now()
    ).with_for_update())
    if account is None or account.deleted_at is not None or not account.enabled or active_session is None:
        raise AccountError(ErrorCode.SESSION_EXPIRED)
    demo = demo_password() is not None
    if (demo or not account.must_change_password) and (current is None or not password_hash.verify(current, account.password_hash)):
        raise AccountError(ErrorCode.INVALID_CREDENTIALS)
    if not demo:
        if len(new.strip()) < PASSWORD_MIN_LENGTH:
            raise AccountError(ErrorCode.PASSWORD_TOO_SHORT)
        if password_hash.verify(new, account.password_hash):
            raise AccountError(ErrorCode.PASSWORD_UNCHANGED)
    account.password_hash = password_hash.hash(new)
    account.must_change_password = False
    database.execute(delete(AccountSession).where(AccountSession.account_id == account.id))
    return account, issue_session(database, account)


def logout(database: Session, token: str) -> None:
    database.execute(delete(AccountSession).where(AccountSession.token_hash == digest(token)))
