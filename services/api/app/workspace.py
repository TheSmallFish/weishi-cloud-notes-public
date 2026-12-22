from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .accounts.router import COOKIE_NAME, COOKIE_PATH, SECONDS_PER_MINUTE, Database, read_session, require_token, session_error
from .accounts.schemas import Transport
from .accounts.service import AccountError, authenticated_account
from .settings import COOKIE_SECURE, SESSION_TTL_MINUTES, WORKSPACE_DIST, WORKSPACE_ORIGINS


router = APIRouter(include_in_schema=False)


@router.get("/")
def homepage():
    return RedirectResponse("/workspace", status_code=302)


@router.get("/workspace")
def workspace(request: Request, database: Database):
    origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin not in WORKSPACE_ORIGINS:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="工作区地址尚未配置")
    index = Path(WORKSPACE_DIST) / "index.html"
    if not index.is_file():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="请先构建工作区前端")
    token, transport = read_session(request)
    if transport == Transport.NATIVE:
        try:
            authenticated_account(database, require_token(token))
        except AccountError as error:
            raise session_error(error) from error
    response = FileResponse(index, headers={
        "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                                   "object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
    })
    if transport == Transport.NATIVE:
        response.set_cookie(COOKIE_NAME, token, max_age=SESSION_TTL_MINUTES * SECONDS_PER_MINUTE,
                            httponly=True, secure=COOKIE_SECURE, samesite="strict", path=COOKIE_PATH)
    return response


def mount_assets(app):
    app.mount("/assets", StaticFiles(directory=Path(WORKSPACE_DIST) / "assets", check_dir=False), name="workspace-assets")
