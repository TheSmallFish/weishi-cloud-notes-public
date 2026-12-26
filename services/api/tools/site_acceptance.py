"""Run a disposable acceptance site from the development computer."""
import argparse
from ipaddress import IPv4Address, IPv4Network
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[3]
API = PROJECT / "services/api"
STATE = PROJECT / ".cache/site-acceptance"
DIST = PROJECT / "apps/web/dist"
DB_PORT = int(os.getenv("WEISHI_ACCEPTANCE_DB_PORT", "15326"))
HTTP_PORT = 18180
EMULATOR_GATEWAY = "10.0.2.2"
LOCAL_ACCEPTANCE_PASSWORD = "123456"
PRIVATE_NETWORKS = tuple(IPv4Network(network) for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
ACCOUNTS = ("DEMO-ADMIN", "DEMO-TEACHER", "DEMO-STUDENT")


def site_address(value: str) -> IPv4Address:
    try:
        address = IPv4Address(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("请输入笔记本的 IPv4 地址。") from error
    if not address.is_loopback and not any(address in network for network in PRIVATE_NETWORKS):
        raise argparse.ArgumentTypeError("验收服务仅绑定本机或私有局域网地址。")
    return address


def check_bind(host, port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind((host, port))
    except OSError as error:
        raise SystemExit(f"地址无法绑定 {host}:{port}。请核对本机地址和端口占用。") from error


def acceptance_password(path: Path, *, local_only: bool) -> str:
    if not path.exists():
        password = LOCAL_ACCEPTANCE_PASSWORD if local_only else secrets.token_hex(10)
        with path.open("x", encoding="utf-8") as file:
            file.write("验收账号\t密码\n")
            for login in ACCOUNTS:
                file.write(f"{login}\t{password}\n")
    return path.read_text(encoding="utf-8").splitlines()[1].split("\t")[1]


def start_database(host, http_port):
    from dotenv import load_dotenv
    from . import start_demo_database as demo

    demo.STATE = STATE / "mysql"
    demo.DATA = demo.STATE / "data"
    demo.ENV = STATE / ".env"
    demo.DEMO_DATABASE = "weishi_acceptance"
    demo.DEMO_USER = "weishi_acceptance"
    demo.start(DB_PORT)
    load_dotenv(demo.ENV, override=True)
    if os.environ["WEISHI_DB_PORT"] != str(DB_PORT):
        raise SystemExit("验收库连接配置有误。")
    os.environ.update(
        WEISHI_DEMO_PASSWORD="",
        WEISHI_WORKSPACE_DIST=str(DIST),
        WEISHI_COOKIE_SECURE="false",
        WEISHI_WEB_ORIGIN=f"http://{host}:{http_port}",
        WEISHI_WORKSPACE_ORIGINS=",".join(f"http://{address}:{http_port}" for address in {host, EMULATOR_GATEWAY}),
    )

    from sqlalchemy import select, text
    from sqlalchemy.orm import Session
    from app.accounts.models import Account
    from app.database import engine
    from .seed_teaching_demo import populate

    with engine().connect() as conn:
        actual = Path(conn.scalar(text("SELECT @@datadir")))
        if actual.resolve() != demo.DATA.resolve():
            raise SystemExit("连接地址与验收库目录不一致。")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=API, check=True)
    with Session(engine()) as db, db.begin():
        if db.scalar(select(Account.id).limit(1)) is None:
            password = acceptance_password(
                STATE / "accounts.tsv", local_only=IPv4Address(host).is_loopback,
            )
            populate(db, password)
    print(f"验收账号文件 {STATE / 'accounts.tsv'}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", type=site_address, default=IPv4Address("127.0.0.1"))
    parser.add_argument("--port", type=int, default=HTTP_PORT)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("HTTP 端口请使用 1024 到 65535。")
    if not (DIST / "index.html").is_file():
        raise SystemExit("请先在 apps/web 执行 npm run build。")
    if not 1024 <= DB_PORT <= 65535 or DB_PORT == args.port:
        parser.error("WEISHI_ACCEPTANCE_DB_PORT 必须是与 HTTP 端口不同的 1024 到 65535 之间的端口。")
    host = str(args.bind)
    check_bind(host, args.port)
    STATE.mkdir(parents=True, exist_ok=True)
    start_database(host, args.port)

    import uvicorn

    print(f"验收入口 http://{host}:{args.port}/workspace", flush=True)
    uvicorn.run("app.main:app", host=host, port=args.port)


if __name__ == "__main__":
    main()
