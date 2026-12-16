# 唯实云记网站部署

这是给服务器维护人员的私有部署包，包含编译后的 Web、Python 服务代码和数据库迁移。不要把压缩包放进网站公开目录。使用者只需网站地址和管理员分配的账号。软件需要在线访问服务，服务器关机后手机也无法同步课程。

## 首次部署

准备独立 Linux 主机、Docker Engine、Docker Compose v2、Python 3 和一个可用域名。DNS 的 A 记录指向服务器公网 IPv4，如设置 AAAA，IPv6 也应能连到同一台服务器。将 TCP 80、443 留给 Caddy。MySQL 和 API 不需要对外开放端口。首次构建需要联网获取镜像和 Python 依赖。部署前检查域名使用、素材授权和校方数据使用范围，先用合成测试数据验收。

将压缩包私下传至服务器，解压到独立目录。进入包含 compose.yaml 的 weishi-site 目录，把命令里的 lab.example.org 换成你自己的域名。不要附带 https://、端口或路径。

```bash
python3 configure_site.py lab.example.org
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
docker compose exec api python bootstrap_admin.py
```

配置程序只在首次生成 .env，其中包含随机数据库密码。初始化管理员时按提示输入账号、姓名及至少 10 个字符的密码。密码输入时终端不回显。该工具仅在账号表为空时有效。请把 .env 和备份单独加密保管，不要发给师生或上传 GitHub。

Caddy 负责 HTTPS，MySQL 就绪后 API 执行 Alembic 迁移，再启动服务。访问网站根地址会进入 /workspace。核对以下两项。

```bash
curl -fsS https://lab.example.org/api/health
curl -fsSL https://lab.example.org/ -o /dev/null
```

第一条应返回 {"status":"ok"}，第二条应成功退出。随后用管理员账号登录，创建教师与学生，分别登录验证建课、加入、提交和批阅。新建账号的临时密码需私下交给本人。批量导入新用户后，在人员管理中重置初始密码再逐人分发。此包不包含演示账号和原数据库。手机浏览器可以打开同一网址，具体兼容性需在目标机验证。

## 运维与更新

- 执行 `docker compose logs --tail=80 database api web` 查看启动情况。检查数据库就绪、迁移、域名解析、端口占用、系统时间和 HTTPS 证书签发。不要在公开渠道粘贴含凭据或教学数据的日志。
- 管理员应限制服务器登录、设置登录请求限流、安排异地备份与恢复演练，并在对公众开放前核查隐私说明、账号回收和数据保留规则。
- 更新前把原部署包与 .env 留存到受控位置，暂停写入并备份数据库。以下命令在服务器上的部署目录执行。备份包含学生数据、附件和会话，应限制访问。

```bash
umask 077
docker compose exec -T database sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" exec mysqldump -u weishi_cloud --single-transaction --hex-blob --no-tablespaces weishi_cloud' > "../weishi-$(date +%Y%m%d-%H%M%S).sql"
```

确认备份成功并在隔离环境验证恢复。解压新包到新目录，沿用原 .env、项目名和数据卷，重新运行 `docker compose up -d --build --wait`。若迁移后需要回退，先在独立环境恢复原备份，配套使用旧包并核对数据，再切换访问。日常停止用 `docker compose stop`，恢复用 `docker compose start`。删除数据卷会丢失持久化数据。

站点使用 [Caddy 自动 HTTPS](https://caddyserver.com/docs/automatic-https) 和 [Compose 启动依赖](https://docs.docker.com/compose/how-tos/startup-order/)。域名变化也需要同步重建鸿蒙安装包。
