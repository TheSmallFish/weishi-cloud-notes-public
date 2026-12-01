import os

from ..settings import database_url
from .schemas import PASSWORD_MAX_LENGTH


def demo_password() -> str | None:
    password = os.getenv("WEISHI_DEMO_PASSWORD")
    if not password:
        return None
    url = database_url()
    if (url.host, url.port, url.database, url.username) != (
        "127.0.0.1", 13306, "weishi_uc01_demo", "weishi_demo",
    ):
        return None
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError("WEISHI_DEMO_PASSWORD exceeds the password limit")
    return password
