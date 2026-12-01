from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from fastapi.responses import JSONResponse

from ..settings import ACCOUNT_PAGE_SIZE
from . import management
from .management import ManagementError, ManagementFailure
from .management_schemas import AccountAction, AccountChanges, AccountChangeView, AccountPage, IssuedPassword, ManagedAccount, NewAccount
from .models import DISPLAY_NAME_LIMIT, Role
from .router import Database, read_session, require_token, session_error
from .service import AccountError


router = APIRouter(prefix="/api/admin/accounts", tags=["人员与角色维护"])
FAILURE_STATUS = {
    ManagementError.FORBIDDEN: status.HTTP_403_FORBIDDEN,
    ManagementError.PASSWORD_CHANGE_REQUIRED: status.HTTP_403_FORBIDDEN,
    ManagementError.NOT_FOUND: status.HTTP_404_NOT_FOUND,
    ManagementError.DUPLICATE: status.HTTP_409_CONFLICT,
    ManagementError.OWN_ACCESS: status.HTTP_409_CONFLICT,
    ManagementError.DELETED: status.HTTP_409_CONFLICT,
    ManagementError.ACTIVE_COURSES: status.HTTP_409_CONFLICT,
}


class AdministratorRoute:
    def __init__(self, request: Request, response: Response, database: Database):
        self.database = database
        mutation = request.method not in ("GET", "HEAD")
        token, _ = read_session(request, mutation=mutation)
        try:
            self.actor = management.require_administrator(database, require_token(token), mutation=mutation)
        except AccountError as error:
            raise session_error(error) from error
        response.headers["Cache-Control"] = "no-store"


Administrator = Annotated[AdministratorRoute, Depends()]


@router.get("", response_model=AccountPage)
def list_accounts(
    admin: Administrator,
    q: Annotated[str, Query(max_length=DISPLAY_NAME_LIMIT)] = "",
    enabled: bool | None = None,
    deleted: bool = False,
    after: Annotated[int, Query(ge=0)] = 0,
    role: Role | None = None,
    page_size: Annotated[int | None, Query(ge=1)] = None,
):
    size = min(page_size or ACCOUNT_PAGE_SIZE, ACCOUNT_PAGE_SIZE)
    return management.list_accounts(admin.database, q.strip(), enabled, after, size, role=role, deleted=deleted)


@router.post("", response_model=IssuedPassword, status_code=status.HTTP_201_CREATED)
def create_account(body: NewAccount, admin: Administrator):
    return management.create_account(admin.database, admin.actor, body)


@router.put("/{account_id}", response_model=ManagedAccount)
def update_account(account_id: int, body: AccountChanges, admin: Administrator):
    return management.update_account(admin.database, admin.actor, account_id, body)


@router.post("/{account_id}/reset-password", response_model=IssuedPassword)
def reset_password(account_id: int, body: AccountAction, admin: Administrator):
    return management.reset_password(admin.database, admin.actor, account_id, body.reason)


@router.post("/{account_id}/delete", response_model=ManagedAccount)
def delete_account(account_id: int, body: AccountAction, admin: Administrator):
    return management.change_deletion(admin.database, admin.actor, account_id, body.reason, deleted=True)


@router.post("/{account_id}/restore", response_model=ManagedAccount)
def restore_account(account_id: int, body: AccountAction, admin: Administrator):
    return management.change_deletion(admin.database, admin.actor, account_id, body.reason, deleted=False)


@router.get("/{account_id}/history", response_model=list[AccountChangeView])
def account_history(account_id: int, admin: Administrator, before: Annotated[int | None, Query(gt=0)] = None):
    return management.account_history(admin.database, account_id, before, ACCOUNT_PAGE_SIZE)


def management_error(error: ManagementFailure) -> JSONResponse:
    detail = {"code": error.code.value}
    if error.conflicts:
        detail["existing_accounts"] = [account.model_dump(mode="json") for account in error.conflicts]
    return JSONResponse(
        status_code=FAILURE_STATUS[error.code], content={"detail": detail}, headers={"Cache-Control": "no-store"},
    )
