from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

from .models import CHANGE_REASON_LIMIT, DISPLAY_NAME_LIMIT, LOGIN_NAME_LIMIT, PERSONNEL_ID_LIMIT, Account, Role


PersonnelId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=PERSONNEL_ID_LIMIT)]
LoginName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LOGIN_NAME_LIMIT)]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=DISPLAY_NAME_LIMIT)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=CHANGE_REASON_LIMIT)]
Roles = Annotated[set[Role], Field(min_length=1, max_length=len(Role))]


class AccountChanges(BaseModel):
    display_name: DisplayName
    roles: Roles
    enabled: bool
    reason: Reason


class NewAccount(AccountChanges):
    personnel_id: PersonnelId | None = None
    login_name: LoginName

    @model_validator(mode='after')
    def default_personnel_id(self):
        if self.personnel_id is None:
            self.personnel_id = self.login_name
        return self


class AccountAction(BaseModel):
    reason: Reason


class ManagedAccount(BaseModel):
    id: int
    personnel_id: str
    login_name: str
    display_name: str
    roles: list[Role]
    enabled: bool
    must_change_password: bool
    deleted_at: datetime | None = None

    @classmethod
    def from_account(cls, account: Account):
        return cls(
            id=account.id, personnel_id=account.personnel_id, login_name=account.login_name,
            display_name=account.display_name, roles=sorted(Role(link.role) for link in account.roles),
            enabled=account.enabled, must_change_password=account.must_change_password,
            deleted_at=account.deleted_at,
        )


class AccountPage(BaseModel):
    accounts: list[ManagedAccount]
    next_after: int | None


class IssuedPassword(BaseModel):
    account: ManagedAccount
    initial_password: str


class AccountChangeView(BaseModel):
    id: int
    actor_login: str
    action: str
    before: ManagedAccount | None
    after: ManagedAccount
    reason: str
    occurred_at: datetime
