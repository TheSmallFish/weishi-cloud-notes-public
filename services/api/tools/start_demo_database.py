"""Start an isolated MySQL demo database without changing the installed MySQL service."""

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import time
from pathlib import Path

from dotenv import dotenv_values
import pymysql


ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".runtime" / "mysql-demo"
DATA = STATE / "data"
ENV = ROOT / ".env"
HOST = "127.0.0.1"
DEMO_DATABASE = "weishi_uc01_demo"
DEMO_USER = "weishi_demo"
DEFAULT_PORT = 13306
STARTUP_TIMEOUT = 35
SECRET_BYTES = 24


def connection_ready(port: int, password: str) -> bool:
    try:
        with pymysql.connect(
            host=HOST, port=port, user=DEMO_USER, password=password,
            database=DEMO_DATABASE, connect_timeout=1
        ):
            return True
    except pymysql.MySQLError:
        return False


def port_is_open(port: int) -> bool:
    try:
        with socket.create_connection((HOST, port), timeout=1):
            return True
    except OSError:
        return False


def initialize(arguments: list[str], port: int, password: str) -> Path:
    if port_is_open(port):
        raise SystemExit(f"端口 {port} 已被占用。")
    DATA.mkdir(exist_ok=False)
    log_path = STATE / "initialize.log"
    with log_path.open("wb") as log:
        result = subprocess.run(arguments + ["--initialize-insecure", "--console"], stdout=log, stderr=log)
    if result.returncode:
        raise SystemExit(f"MySQL 初始化失败，请查看 {log_path}")
    bootstrap = STATE / "initial-user.sql"
    root_password = secrets.token_urlsafe(SECRET_BYTES)
    bootstrap.write_text(
        f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{root_password}';\n"
        f"CREATE DATABASE {DEMO_DATABASE} CHARACTER SET utf8mb4;\n"
        f"CREATE USER '{DEMO_USER}'@'{HOST}' IDENTIFIED BY '{password}';\n"
        f"GRANT ALL PRIVILEGES ON {DEMO_DATABASE}.* TO '{DEMO_USER}'@'{HOST}';\n",
        encoding="ascii",
    )
    return bootstrap


def start(port: int) -> None:
    mysql = shutil.which("mysqld")
    if mysql is None:
        raise SystemExit("找不到 mysqld，请将本机 MySQL 的 bin 目录加入 PATH。")
    config = dotenv_values(ENV)
    if ENV.exists():
        if config.get("WEISHI_DB_NAME") != DEMO_DATABASE or config.get("WEISHI_DB_USER") != DEMO_USER:
            raise SystemExit("当前 .env 指向其他数据库，保留原配置。")
        port = int(config["WEISHI_DB_PORT"])
        password = str(config["WEISHI_DB_PASSWORD"])
    else:
        password = secrets.token_urlsafe(SECRET_BYTES)
    if connection_ready(port, password):
        print(f"演示 MySQL 正在 {HOST}:{port} 运行。")
        return
    if port_is_open(port):
        raise SystemExit(f"端口 {port} 已被其他服务占用，或演示库账号配置有误。")

    STATE.mkdir(parents=True, exist_ok=True)
    arguments = [mysql, "--no-defaults", f"--datadir={DATA}"]
    bootstrap = None
    if not DATA.exists():
        bootstrap = initialize(arguments, port, password)
    elif not ENV.exists():
        raise SystemExit("检测到以前初始化的演示数据目录。请恢复其 .env，或另备一个开发库。")

    arguments += [f"--port={port}", f"--bind-address={HOST}", "--mysqlx=OFF", "--console"]
    if bootstrap is not None:
        arguments.append(f"--init-file={bootstrap}")
    log_path = STATE / "server.log"
    with log_path.open("ab") as log:
        process = subprocess.Popen(
            arguments, stdout=log, stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            start_new_session=os.name != "nt",
        )
    deadline = time.monotonic() + STARTUP_TIMEOUT
    while time.monotonic() < deadline and process.poll() is None:
        if connection_ready(port, password):
            if bootstrap is not None:
                bootstrap.unlink()
                ENV.write_text(
                    f"WEISHI_DB_HOST={HOST}\nWEISHI_DB_PORT={port}\n"
                    f"WEISHI_DB_NAME={DEMO_DATABASE}\nWEISHI_DB_USER={DEMO_USER}\n"
                    f"WEISHI_DB_PASSWORD={password}\n"
                    "WEISHI_WEB_ORIGIN=http://127.0.0.1:5173\nWEISHI_COOKIE_SECURE=false\n",
                    encoding="ascii",
                )
            print(f"演示 MySQL 已启动在 {HOST}:{port}。")
            return
        time.sleep(0.5)
    if process.poll() is None:
        process.terminate()
        process.wait()
    if bootstrap is not None:
        bootstrap.unlink(missing_ok=True)
    raise SystemExit(f"演示 MySQL 无法启动，请查看 {log_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    options = parser.parse_args()
    if not 1024 <= options.port <= 65535:
        parser.error("--port 必须在 1024 到 65535 之间")
    start(options.port)
