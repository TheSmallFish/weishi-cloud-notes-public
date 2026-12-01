from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from ..database import get_database
from ..settings import COOKIE_SECURE, PASSWORD_MIN_LENGTH, SESSION_TTL_MINUTES, WEB_ORIGIN, WORKSPACE_ORIGINS
from . import service
from .models import Account
from .schemas import AccountView, LoginInput, PasswordInput, ProfileInput, SessionView, Transport
from .service import ErrorCode


AUTH_PREFIX = "/api/auth"
COOKIE_NAME = "weishi_session"
COOKIE_PATH = "/api"
SECONDS_PER_MINUTE = 60
router = APIRouter(prefix=AUTH_PREFIX, tags=["账号与会话"])
Database = Annotated[Session, Depends(get_database, scope="function")]


def require_web_origin(request: Request) -> None:
    if request.headers.get("origin") not in WORKSPACE_ORIGINS | {WEB_ORIGIN}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "INVALID_ORIGIN"})


def read_session(request: Request, *, mutation: bool = False) -> tuple[str | None, Transport]:
    authorization = request.headers.get("authorization")
    if authorization:
        scheme, _, token = authorization.partition(" ")
        return (token if scheme.lower() == "bearer" else None), Transport.NATIVE
    token = request.cookies.get(COOKIE_NAME)
    if mutation and token:
        require_web_origin(request)
    return token, Transport.BROWSER


def require_token(token: str | None) -> str:
    if not token:
        raise service.AccountError(ErrorCode.SESSION_EXPIRED)
    return token


def issue_response(response: Response, account: Account, token: str, transport: Transport) -> SessionView:
    response.headers["Cache-Control"] = "no-store"
    if transport == Transport.BROWSER:
        response.set_cookie(
            COOKIE_NAME, token,
            max_age=SESSION_TTL_MINUTES * SECONDS_PER_MINUTE,
            httponly=True, secure=COOKIE_SECURE, samesite="strict", path=COOKIE_PATH,
        )
    return SessionView(account=AccountView.from_account(account), token=token if transport == Transport.NATIVE else None)


def session_error(error: service.AccountError) -> HTTPException:
    if error.code in (ErrorCode.INVALID_CREDENTIALS, ErrorCode.SESSION_EXPIRED):
        response_status = status.HTTP_401_UNAUTHORIZED
    elif error.code == ErrorCode.ACCOUNT_DISABLED:
        response_status = status.HTTP_403_FORBIDDEN
    else:
        response_status = status.HTTP_422_UNPROCESSABLE_CONTENT
    detail = {"code": error.code.value}
    if error.code == ErrorCode.PASSWORD_TOO_SHORT:
        detail["min_length"] = PASSWORD_MIN_LENGTH
    return HTTPException(response_status, detail=detail, headers={"Cache-Control": "no-store"})


@router.post("/login", response_model=SessionView, response_model_exclude_none=True)
def sign_in(body: LoginInput, request: Request, response: Response, database: Database):
    if body.transport == Transport.BROWSER:
        require_web_origin(request)
    try:
        account, token = service.login(database, body.login_name, body.password)
        return issue_response(response, account, token, body.transport)
    except service.AccountError as error:
        raise session_error(error) from error


@router.get("/me", response_model=AccountView)
def current_account(request: Request, response: Response, database: Database):
    token, _ = read_session(request)
    try:
        account = service.authenticated_account(database, require_token(token))
        response.headers["Cache-Control"] = "no-store"
        return AccountView.from_account(account)
    except service.AccountError as error:
        raise session_error(error) from error


@router.put("/profile", response_model=AccountView)
def update_profile(body: ProfileInput, request: Request, response: Response, database: Database):
    token, _ = read_session(request, mutation=True)
    try:
        account = service.authenticated_account(database, require_token(token))
        if body.contact is not None:
            account.contact = body.contact
        if body.phone_number is not None:
            account.phone_number = body.phone_number
        response.headers["Cache-Control"] = "no-store"
        return AccountView.from_account(account)
    except service.AccountError as error:
        raise session_error(error) from error


@router.post("/password", response_model=SessionView, response_model_exclude_none=True)
def update_password(body: PasswordInput, request: Request, response: Response, database: Database):
    token, transport = read_session(request, mutation=True)
    try:
        account, next_token = service.change_password(database, require_token(token), body.current_password, body.new_password)
        return issue_response(response, account, next_token, transport)
    except service.AccountError as error:
        raise session_error(error) from error


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def sign_out(request: Request, response: Response, database: Database):
    token, transport = read_session(request, mutation=True)
    if token:
        service.logout(database, token)
    if transport == Transport.BROWSER:
        response.delete_cookie(COOKIE_NAME, httponly=True, secure=COOKIE_SECURE, samesite="strict", path=COOKIE_PATH)
    response.headers["Cache-Control"] = "no-store"
