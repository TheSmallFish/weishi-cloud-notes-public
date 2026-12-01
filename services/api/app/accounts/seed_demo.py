"""Seed fictitious accounts in a development database with generated credentials."""

import argparse
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..database import engine
from .demo_config import demo_password
from .management import initial_password
from .models import Account, AccountRole, AccountSession, Role
from .service import password_hash


DEMO_ACCOUNTS = (
    # Login name, personnel ID, display name, assigned roles, enabled.
    ("DEMO-STUDENT", "DEMO-STUDENT", "演示学生", (Role.STUDENT,), True),
    ("DEMO-TEACHER", "DEMO-TEACHER", "演示教师", (Role.TEACHER,), True),
    ("DEMO-ADMIN", "DEMO-ADMIN", "演示管理员", (Role.ADMIN,), True),
    ("DEMO-MULTI", "DEMO-MULTI", "演示双角色", (Role.TEACHER, Role.STUDENT), True),
    ("DEMO-DISABLED", "DEMO-DISABLED", "演示停用账号", (Role.STUDENT,), False),
    ("2099000001", "2099000001", "演示学号学生", (Role.STUDENT,), True),
    ("lab.instructor", "DEMO-STAFF-028", "演示实验教师", (Role.TEACHER,), True),
)
CREDENTIALS = Path(".runtime/demo-accounts.txt")


def seed() -> None:
    CREDENTIALS.parent.mkdir(exist_ok=True)
    entries = []
    with Session(engine()) as database, database.begin():
        for login_name, personnel_id, name, roles, enabled in DEMO_ACCOUNTS:
            existing = database.scalar(select(Account.id).where(Account.login_name == login_name))
            if existing is not None:
                continue
            temporary_password = initial_password()
            database.add(Account(
                login_name=login_name, personnel_id=personnel_id, display_name=name, enabled=enabled,
                password_hash=password_hash.hash(temporary_password),
                roles=[AccountRole(role=role.value) for role in roles],
                must_change_password=demo_password() is None,
            ))
            entries.append(f"{login_name}\t{temporary_password}")
    if entries:
        needs_header = not CREDENTIALS.exists()
        with CREDENTIALS.open("a", encoding="utf-8") as credentials:
            if needs_header:
                credentials.write("登录账号\t初始密码\n")
            credentials.write("\n".join(entries) + "\n")
        print(f"已发放 {len(entries)} 个新增演示账号，凭证保存在 {CREDENTIALS}")
    else:
        print(f"已有演示账号，继续使用本机凭证 {CREDENTIALS}")


def reset_passwords() -> None:
    password = demo_password()
    if password is None:
        raise SystemExit("请配置独立演示库及 WEISHI_DEMO_PASSWORD。")
    with Session(engine()) as database, database.begin():
        accounts = database.scalars(select(Account).order_by(Account.id).with_for_update()).all()
        for account in accounts:
            account.password_hash = password_hash.hash(password)
            account.must_change_password = False
        database.execute(delete(AccountSession))
        entries = [f"{account.login_name}\t{password}" for account in accounts]
    CREDENTIALS.parent.mkdir(exist_ok=True)
    CREDENTIALS.write_text("登录账号\t初始密码\n" + "\n".join(entries) + "\n", encoding="utf-8")
    print(f"已重置 {len(entries)} 个演示账号的密码。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev", action="store_true", required=True, help="确认当前配置指向开发数据库")
    parser.add_argument("--reset-passwords", action="store_true", help="只重置独立演示库的账号密码和会话")
    args = parser.parse_args()
    if args.reset_passwords:
        reset_passwords()
    else:
        seed()
