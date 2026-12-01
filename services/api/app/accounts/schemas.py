from enum import Enum
import re

from pydantic import AliasChoices, BaseModel, Field, field_validator

from .models import LOGIN_NAME_LIMIT, PHONE_NUMBER_LIMIT, Account, Role


PASSWORD_MAX_LENGTH = 128


class Transport(str, Enum):
    BROWSER = "browser"
    NATIVE = "native"


class LoginInput(BaseModel):
    login_name: str = Field(
        min_length=1,
        max_length=LOGIN_NAME_LIMIT,
        validation_alias=AliasChoices("login_name", "personnel_id"),
    )
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)
    transport: Transport

    @field_validator("login_name", mode="before")
    @classmethod
    def trim_login_name(cls, value):
        return value.strip() if isinstance(value, str) else value


class PasswordInput(BaseModel):
    current_password: str | None = Field(default=None, min_length=1, max_length=PASSWORD_MAX_LENGTH)
    new_password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)


class ProfileInput(BaseModel):
    contact: str | None = Field(default=None, max_length=120)
    phone_number: str | None = Field(default=None, max_length=32)

    @field_validator("phone_number")
    @classmethod
    def normalize_phone(cls, value):
        if value is None:
            return None
        if not value.strip():
            return ''
        number = re.sub(r"[\s()-]+", "", value)
        if len(number) > PHONE_NUMBER_LIMIT or not re.fullmatch(r"\+?[0-9]{7,15}", number):
            raise ValueError("invalid telephone number")
        return number


class AccountView(BaseModel):
    personnel_id: str
    login_name: str
    display_name: str
    contact: str
    phone_number: str
    roles: list[Role]
    must_change_password: bool

    @classmethod
    def from_account(cls, account: Account):
        return cls(
            personnel_id=account.personnel_id,
            login_name=account.login_name,
            display_name=account.display_name,
            contact=account.contact,
            phone_number=account.phone_number,
            roles=sorted(Role(link.role) for link in account.roles),
            must_change_password=account.must_change_password,
        )


class SessionView(BaseModel):
    account: AccountView
    token: str | None = None
