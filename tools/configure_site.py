"""Generate a private deployment environment once. Run next to compose.yaml."""
import os
from pathlib import Path
import re
import secrets
import sys


def validate_domain(value):
    domain = value.strip().lower()
    labels = domain.split(".")
    if (len(domain) > 253 or len(labels) < 2 or labels[-1] in {"test", "local", "example", "invalid", "localhost"}
            or not re.fullmatch("[a-z]{2,63}", labels[-1])
            or not all(re.fullmatch("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s) for s in labels)):
        raise ValueError("请输入完整的公网域名，不含协议、端口或路径。")
    return domain


def main():
    if len(sys.argv) != 2:
        raise SystemExit("用法：python3 configure_site.py 站点域名")
    try:
        host = validate_domain(sys.argv[1])
    except ValueError as error:
        raise SystemExit(str(error)) from None
    folder = Path(__file__).resolve().parent
    if not (folder / "compose.yaml").exists():
        raise SystemExit("请在解压后的网站部署目录中运行。")
    try:
        fd = os.open(folder / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SystemExit("已有 .env。升级时沿用原有文件，不重新生成数据库密码。") from None
    with os.fdopen(fd, "w", encoding="ascii", newline="\n") as f:
        f.write(f"SITE_HOST={host}\nDB_PASSWORD={secrets.token_hex(32)}\nDB_ROOT_PASSWORD={secrets.token_hex(32)}\n")
    print(f"已生成本机配置，站点为 https://{host}。请保护 .env。")


if __name__ == "__main__":
    main()
