# 唯实云记源码与验收说明

源码包包含鸿蒙主工程、Web 工作区、FastAPI 服务、数据库迁移、测试和部署脚本。请解压到较短的英文路径，在包含 apps、services、tools 的目录打开 PowerShell。解压后的构建无需安装 Git。首次安装依赖需要网络或相应的本地缓存。

## 启动教学演示

准备 Python 3.10–3.12、Node.js 22.12 以上及 npm、MySQL 8。确认 mysqld 所在的 bin 目录已加入 PATH。请勿用已有的教学库代替验收库。

```powershell
npm.cmd --prefix apps/web ci
npm.cmd --prefix apps/web test
npm.cmd --prefix apps/web run build
python -m venv services/api/.venv
& ./services/api/.venv/Scripts/python.exe -m pip install -r services/api/requirements.txt
Set-Location services/api
& ./.venv/Scripts/python.exe -m tools.site_acceptance
```

保留这个窗口，浏览器访问 http://127.0.0.1:18180/workspace 。首次运行会初始化独立数据库。账号保存在解压根目录的 `.cache/site-acceptance/accounts.tsv`。绑定本机地址新建验收库时，`DEMO-ADMIN`、`DEMO-TEACHER`、`DEMO-STUDENT` 的默认密码为 `123456`。默认用本机 MySQL 端口 `15326`。同一台电脑已运行另一套验收站点时，可用另一个解压目录，在启动前设置 `$env:WEISHI_ACCEPTANCE_DB_PORT = '15327'`，并在启动命令加 `--port 18190`。再次运行该解压目录时沿用原来的端口。局域网联验时追加 `--bind` 和本机私有地址，按账号文件登录。仅在可信网络使用演示数据。

需要复现单机验收场景时，从另一个 PowerShell 窗口进入解压目录的 `services/api`，运行以下命令。并行复验若配置了独立的 MySQL 端口，在这个窗口也设置相同的 `WEISHI_ACCEPTANCE_DB_PORT`。

```powershell
& ./.venv/Scripts/python.exe -m tools.seed_local_acceptance
```

学生使用 `WS-ACCEPT-STUDENT`，密码沿用账号文件中 `DEMO-STUDENT` 的初始密码。教师使用 `DEMO-TEACHER`，进入「航空测量实验·单机验收 → 光电测量·现场登记与报告」。样例只添加到隔离验收库，重复运行沿用已有数据。

## 构建鸿蒙工程

准备 DevEco Studio、工程所需 SDK 6.1.1 (API 24) 和 devecocli。另开 PowerShell，回到解压根目录。

```powershell
python tools/test_harmony_source.py
python tools/prepare_harmony_acceptance.py
python tools/package_release.py --only harmony
```

验收工程默认连接模拟器宿主机 http://10.0.2.2:18180 。如需指定服务地址，在第二条命令后追加 --origin 和实际地址。仅生成工程时再加 --prepare-only。请用 DevEco Studio 打开命令打印的工程目录，按设备配置签名。源码或地址改变后工程目录可能变化。

最后一条命令生成未签名的发布预览包，未配置正式域名。签名文件、个人账号、数据库、上传附件及暂停适配的 4.2 试验工程均不随包提供。nova 12 Pro 的 HarmonyOS 4.2 采用浏览器演示，原生启动和卸载问题仍未解决。

## 网站与复测

在根目录运行 `python tools/package_release.py --only web` 生成网站包。正式部署的域名、服务器、环境配置及数据备份见 deploy/README.md。网站包不包含演示账号。

教师在同一实验对照课程列表、进度和汇总导出。学生免交后待交人数应减少，实验撤销或课程归档后应为零。尚未布置小测时明细显示“未布置”，布置后区分“未交”和“已交”。后端联调脚本 services/api/tools/verify_lab_workflow.py 仅面向单独的本地演示环境，勿直接用于正式数据库。
