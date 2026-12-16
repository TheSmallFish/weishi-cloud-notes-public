"""Create the first administrator once on an empty installation."""
import getpass
import sys
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.accounts.management import ChangeAction, record_change
from app.accounts.management_schemas import ManagedAccount, NewAccount
from app.accounts.models import Account, AccountRole, Role
from app.accounts.schemas import PASSWORD_MAX_LENGTH
from app.accounts.service import password_hash
from app.database import engine, verify_database_schema
from app.settings import PASSWORD_MIN_LENGTH, database_url


def bootstrap(login: str, name: str, password: str) -> None:
    if database_url().database == "weishi_uc01_demo":
        raise ValueError("本命令仅用于新站点，演示库请使用演示账号。")
    user = NewAccount(login_name=login, display_name=name, roles={Role.ADMIN}, enabled=True, reason="首次部署")
    if len(password.strip()) < PASSWORD_MIN_LENGTH or len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"请设置 {PASSWORD_MIN_LENGTH} 至 {PASSWORD_MAX_LENGTH} 个字符的密码。")
    verify_database_schema()
    with engine().connect() as conn:
        if conn.scalar(text("SELECT GET_LOCK('weishi_first_admin', 5)")) != 1:
            raise ValueError("已有初始化任务正在运行。")
        try:
            conn.commit()
            with Session(bind=conn) as db, db.begin():
                if db.scalar(select(Account.id).limit(1)) is not None:
                    raise ValueError("站点已有账号，已取消初始化。请在人员管理中添加新账号。")
                admin = Account(login_name=user.login_name, personnel_id=user.personnel_id,
                                display_name=user.display_name, password_hash=password_hash.hash(password),
                                roles=[AccountRole(role=Role.ADMIN.value)], enabled=True, must_change_password=False)
                db.add(admin)
                db.flush()
                record_change(db, admin, ChangeAction.CREATE, None, ManagedAccount.from_account(admin), user.reason)
        finally:
            conn.execute(text("SELECT RELEASE_LOCK('weishi_first_admin')"))


if __name__ == "__main__":
    if not sys.stdin.isatty():
        raise SystemExit("请在交互终端运行，密码不通过命令行参数提供。")
    account = input("管理员账号 > ")
    name = input("显示姓名 > ")
    secret = getpass.getpass("密码 > ")
    if secret != getpass.getpass("请再输入一次 > "):
        raise SystemExit("两次密码不一致。")
    try:
        bootstrap(account, name, secret)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print("管理员已创建，请通过站点登录并按需开通师生账号。")
