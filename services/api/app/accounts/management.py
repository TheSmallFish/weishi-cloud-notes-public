import secrets
from datetime import timezone
from enum import Enum

from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..courses.models import Course
from ..settings import PASSWORD_MIN_LENGTH
from .demo_config import demo_password
from .management_schemas import AccountChanges, AccountChangeView, AccountPage, IssuedPassword, ManagedAccount, NewAccount
from .models import Account, AccountChange, AccountRole, AccountSession, Role
from .schemas import PASSWORD_MAX_LENGTH
from .service import authenticated_account, password_hash, utc_now


INITIAL_PASSWORD_BYTES = 18
MYSQL_DUPLICATE_ENTRY = 1062


class ManagementError(str, Enum):
    FORBIDDEN = "ACCOUNT_MANAGEMENT_FORBIDDEN"
    PASSWORD_CHANGE_REQUIRED = "PASSWORD_CHANGE_REQUIRED"
    NOT_FOUND = "PERSONNEL_NOT_FOUND"
    DUPLICATE = "PERSONNEL_DUPLICATE"
    OWN_ACCESS = "OWN_ADMIN_ACCESS"
    DELETED = "PERSONNEL_DELETED"
    ACTIVE_COURSES = "PERSONNEL_ACTIVE_COURSES"


class ChangeAction(str, Enum):
    CREATE = "create"
    UPDATE = "update"
    RESET_PASSWORD = "reset_password"
    DELETE = "delete"
    RESTORE = "restore"


class ManagementFailure(Exception):
    def __init__(self, code: ManagementError, conflicts: list[ManagedAccount] | None = None):
        self.code = code
        self.conflicts = conflicts
        super().__init__(code.value)


def administrator(database: Session, token: str) -> Account:
    actor = authenticated_account(database, token)
    if actor.must_change_password:
        raise ManagementFailure(ManagementError.PASSWORD_CHANGE_REQUIRED)
    if not any(link.role == Role.ADMIN for link in actor.roles):
        raise ManagementFailure(ManagementError.FORBIDDEN)
    return actor


def require_administrator(database: Session, token: str, *, mutation: bool) -> Account:
    actor = administrator(database, token)
    if mutation:
        # Keep role changes ordered, then re-read privileges after any preceding write.
        database.scalars(
            select(AccountRole.account_id).where(AccountRole.role == Role.ADMIN).order_by(AccountRole.account_id)
            .with_for_update()
        ).all()
        database.expire(actor, ["roles", "enabled", "must_change_password", "deleted_at"])
        return administrator(database, token)
    return actor


def find_account(database: Session, account_id: int, *, mutation: bool = False, include_deleted: bool = False) -> Account:
    query = select(Account).where(Account.id == account_id)
    account = database.scalar(query.with_for_update() if mutation else query)
    if account is None:
        raise ManagementFailure(ManagementError.NOT_FOUND)
    if account.deleted_at is not None and not include_deleted:
        raise ManagementFailure(ManagementError.DELETED)
    return account


def list_accounts(database: Session, query: str, enabled: bool | None, after: int, limit: int, *,
                  role: Role | None = None, deleted: bool = False) -> AccountPage:
    deletion_filter = Account.deleted_at.is_not(None) if deleted else Account.deleted_at.is_(None)
    selection = select(Account).where(Account.id > after, deletion_filter).order_by(Account.id)
    if query:
        selection = selection.where(or_(
            Account.personnel_id.contains(query, autoescape=True),
            Account.login_name.contains(query, autoescape=True),
            Account.display_name.contains(query, autoescape=True),
        ))
    if enabled is not None and not deleted:
        selection = selection.where(Account.enabled == enabled)
    if role is not None:
        selection = selection.where(Account.roles.any(AccountRole.role == role.value))
    accounts = [ManagedAccount.from_account(account) for account in database.scalars(selection.limit(limit + 1))]
    next_after = accounts[limit - 1].id if len(accounts) > limit else None
    return AccountPage(accounts=accounts[:limit], next_after=next_after)


def initial_password() -> str:
    return demo_password() or secrets.token_urlsafe(max(INITIAL_PASSWORD_BYTES, PASSWORD_MIN_LENGTH))[:PASSWORD_MAX_LENGTH]


def record_change(
    database: Session, actor: Account, action: ChangeAction, before: ManagedAccount | None,
    after: ManagedAccount, reason: str,
) -> None:
    database.add(AccountChange(
        account_id=after.id, actor_id=actor.id, actor_login=actor.login_name, action=action.value,
        before_state=before.model_dump(mode="json") if before else None,
        after_state=after.model_dump(mode="json"), reason=reason, occurred_at=utc_now(),
    ))


def conflicting_accounts(database: Session, body: NewAccount) -> list[ManagedAccount]:
    matches = database.scalars(select(Account).where(or_(
        Account.personnel_id == body.personnel_id, Account.login_name == body.login_name,
    )).order_by(Account.id))
    return [ManagedAccount.from_account(account) for account in matches]


def prepare_account_password() -> tuple[str, str]:
    password = initial_password()
    return password, password_hash.hash(password)


def create_account(database: Session, actor: Account, body: NewAccount,
                   *, prepared_password: tuple[str, str] | None = None) -> IssuedPassword:
    conflicts = conflicting_accounts(database, body)
    if conflicts:
        raise ManagementFailure(ManagementError.DUPLICATE, conflicts)
    password, hashed_password = prepared_password or prepare_account_password()
    account = Account(
        personnel_id=body.personnel_id, login_name=body.login_name, display_name=body.display_name,
        roles=[AccountRole(role=role.value) for role in sorted(body.roles)],
        enabled=body.enabled, password_hash=hashed_password, must_change_password=demo_password() is None,
    )
    try:
        with database.begin_nested():
            database.add(account)
            database.flush()
    except IntegrityError as error:
        if error.orig.args and error.orig.args[0] == MYSQL_DUPLICATE_ENTRY:
            raise ManagementFailure(ManagementError.DUPLICATE, conflicting_accounts(database, body)) from error
        raise
    after = ManagedAccount.from_account(account)
    record_change(database, actor, ChangeAction.CREATE, None, after, body.reason)
    return IssuedPassword(account=after, initial_password=password)


def revoke_sessions(database: Session, account: Account) -> None:
    database.execute(delete(AccountSession).where(AccountSession.account_id == account.id))


def update_account(database: Session, actor: Account, account_id: int, body: AccountChanges) -> ManagedAccount:
    account = find_account(database, account_id, mutation=True)
    before = ManagedAccount.from_account(account)
    roles_changed = set(before.roles) != body.roles
    status_changed = before.enabled != body.enabled
    if actor.id == account.id and (not body.enabled or Role.ADMIN not in body.roles):
        raise ManagementFailure(ManagementError.OWN_ACCESS)
    account.display_name = body.display_name
    account.enabled = body.enabled
    if roles_changed:
        account.roles[:] = [link for link in account.roles if link.role in body.roles]
        missing = body.roles - set(before.roles)
        account.roles.extend(AccountRole(role=role.value) for role in sorted(missing))
    if roles_changed or status_changed:
        revoke_sessions(database, account)
    after = ManagedAccount.from_account(account)
    if after != before:
        record_change(database, actor, ChangeAction.UPDATE, before, after, body.reason)
    return after


def reset_password(database: Session, actor: Account, account_id: int, reason: str) -> IssuedPassword:
    account = find_account(database, account_id, mutation=True)
    if actor.id == account.id:
        raise ManagementFailure(ManagementError.OWN_ACCESS)
    before = ManagedAccount.from_account(account)
    password = initial_password()
    account.password_hash = password_hash.hash(password)
    account.must_change_password = demo_password() is None
    revoke_sessions(database, account)
    after = ManagedAccount.from_account(account)
    record_change(database, actor, ChangeAction.RESET_PASSWORD, before, after, reason)
    return IssuedPassword(account=after, initial_password=password)


def change_deletion(database: Session, actor: Account, account_id: int, reason: str, *, deleted: bool) -> ManagedAccount:
    account = find_account(database, account_id, mutation=True, include_deleted=True)
    if actor.id == account.id:
        raise ManagementFailure(ManagementError.OWN_ACCESS)
    before = ManagedAccount.from_account(account)
    if deleted == (account.deleted_at is not None):
        return before
    if deleted and database.scalar(select(Course.id).where(
        Course.teacher_id == account.id, Course.archived_at.is_(None),
    ).limit(1)) is not None:
        raise ManagementFailure(ManagementError.ACTIVE_COURSES)
    account.deleted_at = utc_now() if deleted else None
    account.enabled = False
    revoke_sessions(database, account)
    after = ManagedAccount.from_account(account)
    record_change(database, actor, ChangeAction.DELETE if deleted else ChangeAction.RESTORE, before, after, reason)
    return after


def account_history(database: Session, account_id: int, before: int | None, limit: int) -> list[AccountChangeView]:
    find_account(database, account_id, include_deleted=True)
    query = select(AccountChange).where(AccountChange.account_id == account_id).order_by(AccountChange.id.desc())
    if before is not None:
        query = query.where(AccountChange.id < before)
    return [
        AccountChangeView(
            id=change.id, actor_login=change.actor_login, action=change.action, before=change.before_state,
            after=change.after_state, reason=change.reason,
            occurred_at=change.occurred_at.replace(tzinfo=timezone.utc),
        )
        for change in database.scalars(query.limit(limit))
    ]
