import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL


load_dotenv(Path(__file__).resolve().parents[1] / ".env")


@lru_cache
def database_url() -> URL:
    return URL.create(
        "mysql+pymysql",
        username=os.environ["WEISHI_DB_USER"],
        password=os.environ["WEISHI_DB_PASSWORD"],
        host=os.getenv("WEISHI_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("WEISHI_DB_PORT", "3306")),
        database=os.environ["WEISHI_DB_NAME"],
        query={"charset": "utf8mb4"},
    )


# One connection budget per API process. Extra requests wait outside the worker pool.
DB_POOL_SIZE = int(os.getenv("WEISHI_DB_POOL_SIZE", "5"))
if DB_POOL_SIZE < 1:
    raise ValueError("WEISHI_DB_POOL_SIZE 必须为正整数。")


WEB_ORIGIN = os.getenv("WEISHI_WEB_ORIGIN", "http://127.0.0.1:5173")
COOKIE_SECURE = os.getenv("WEISHI_COOKIE_SECURE", "true").casefold() == "true"
SESSION_TTL_MINUTES = int(os.getenv("WEISHI_SESSION_TTL_MINUTES", "480"))
PASSWORD_MIN_LENGTH = int(os.getenv("WEISHI_PASSWORD_MIN_LENGTH", "10"))
ACCOUNT_PAGE_SIZE = int(os.getenv("WEISHI_ACCOUNT_PAGE_SIZE", "20"))
COURSE_PAGE_SIZE = int(os.getenv("WEISHI_COURSE_PAGE_SIZE", "6"))
if COURSE_PAGE_SIZE < 1:
    raise ValueError("WEISHI_COURSE_PAGE_SIZE 必须为正整数。")
DEFAULT_FILE_BYTES = 20 * 1024 * 1024
LAB_FILE_BYTES = int(os.getenv("WEISHI_LAB_FILE_BYTES", str(DEFAULT_FILE_BYTES)))
IMPORT_ROWS = int(os.getenv("WEISHI_IMPORT_ROWS", "1000"))
IMPORT_FILE_BYTES = int(os.getenv("WEISHI_IMPORT_FILE_BYTES", str(DEFAULT_FILE_BYTES)))
WORKSPACE_DIST = os.getenv(
    "WEISHI_WORKSPACE_DIST", str(Path(__file__).resolve().parents[3] / "apps" / "web" / "dist"),
)
WORKSPACE_ORIGINS = frozenset(
    value.strip() for value in os.getenv("WEISHI_WORKSPACE_ORIGINS", "").split(",") if value.strip()
)
