from asyncio import Semaphore
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from .accounts.management import ManagementFailure
from .accounts.management_router import management_error, router as management_router
from .accounts.router import router as accounts_router
from .courses.router import router as courses_router
from .database import verify_database_schema
from .settings import DB_POOL_SIZE
from .labs.router import router as labs_router
from .system import router as system_router
from .workspace import mount_assets, router as workspace_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await run_in_threadpool(verify_database_schema)
    app.state.database_slots = Semaphore(DB_POOL_SIZE)
    yield


app = FastAPI(title="唯实云记", lifespan=lifespan)
app.include_router(system_router)
app.include_router(accounts_router)
app.include_router(management_router)
app.include_router(courses_router)
app.include_router(labs_router)
app.include_router(workspace_router)
mount_assets(app)


@app.exception_handler(ManagementFailure)
async def account_management_error(request: Request, error: ManagementFailure):
    return management_error(error)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, error: SQLAlchemyError):
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": {"code": "DATABASE_UNAVAILABLE"}},
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    # Return a stable validation code without echoing credentials from a failed request.
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": {"code": "INVALID_INPUT"}},
    )
