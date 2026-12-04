# 演唱会售票系统

DSC5003 · Track 1 数据库应用开发 · Group 10 · Flask + MySQL

观众可以按城市或关键词查找演出，收藏场次，选择座位，取消待支付订单，或在开演前申请退票。管理员可以发布场次、修改演出名称、上下架，以及查看座位库存、日营收和交易流水。支付与退款均为模拟操作。

项目使用 Flask 和 **MySQL 8.0（InnoDB）**。购票事务锁定目标座位行，生成列上的唯一索引限制每个座位最多有一笔有效订单。支付和退款由 MySQL 触发器写入流水，营收视图按场次和交易日汇总金额。课程功能演示与并发实验均使用 MySQL。

## 启动 MySQL 课程版

要求 Python 3.10+、MySQL 8.0.16+。以下命令在项目目录执行。完成首次配置后，Windows 可双击 `启动MySQL版.bat`，保持命令窗口打开，再访问 http://127.0.0.1:5031/。

1. 使用 MySQL 管理员账号创建数据库和应用账号。执行前更换示例密码。

   ```sql
   CREATE DATABASE concert_ticket CHARACTER SET utf8mb4;
   CREATE USER 'concert_app'@'localhost' IDENTIFIED BY 'replace-with-your-password';
   GRANT ALL PRIVILEGES ON concert_ticket.* TO 'concert_app'@'localhost';
   ```

2. 首次安装时，用有权创建触发器的 MySQL 管理员导入表、视图和触发器。Windows PowerShell 示例中的客户端路径按实际安装位置调整。

   ```powershell
   & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -h 127.0.0.1 -u root -p --default-character-set=utf8mb4 -D concert_ticket -e "source schema.sql"
   ```

   上述导入适用于新库。已有库在装好依赖后，可运行 `.\.venv\Scripts\python.exe -m flask --app app init-db` 补建缺少的数据库对象。如果服务器开启了二进制日志并限制触发器创建，用具有相应权限的账号执行初始化。

3. 安装依赖。如果已有 `.env`，打开现有文件核对配置。首次配置时复制示例。

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

   在 `.env` 填写 `DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD` 和 `DB_NAME`。可以用 `python -c "import secrets; print(secrets.token_hex(32))"` 生成会话密钥并填入 `SECRET_KEY`。

4. 载入示例演出、创建后台账号并启动。创建账号时按提示输入自设密码。

   ```powershell
   $env:DB_ENGINE = "mysql"
   .\.venv\Scripts\python.exe -m flask --app app seed-demo
   .\.venv\Scripts\python.exe -m flask --app app create-admin group10_admin
   .\.venv\Scripts\python.exe -m flask --app app run --port 5031
   ```

   浏览器打开 [MySQL 演示站](http://127.0.0.1:5031/)。观众账号在网页注册。管理员登录后进入后台。业务时间统一采用 UTC+8。

### 管理员登录

打开 [MySQL 版登录页](http://127.0.0.1:5031/account/login)。如果当前登录的是观众账号，先退出。此前已配置好的本机课程演示使用账号 `demo_admin`、密码 `Concert5003!`。新安装请用上一步创建的 `group10_admin` 和自己设置的密码。登录后会自动进入管理后台。

## 并发检查与录屏

在独立的 MySQL 测试库运行实验。先初始化该库，把当前 PowerShell 的 `DB_NAME` 设置为测试库名称，并配置有权连接该库的账号。脚本会写入合成用户、场次和订单。

```powershell
$env:DB_ENGINE = "mysql"
.\.venv\Scripts\python.exe test_concurrency.py --workers 10
.\.venv\Scripts\python.exe test_concurrency.py --workers 25
.\.venv\Scripts\python.exe test_concurrency.py --workers 50
```

每组线程同时请求同一座位，预期只有一笔订单成功占位。脚本还检查退款后的重订、超时释放、权限、流水金额与索引命中。计时包含数据库建连和等待行锁。实验条件及实测结果见 [修订版课程报告](Group10-MySQL-report.pdf)。

课程录屏为 5–8 分钟。可以按观众查票及选座、模拟支付和退款、管理员查看库存及流水、MySQL 并发结果的顺序演示。

## 补充演示（SQLite）

如需在没有 MySQL 服务的电脑上快速体验页面，可在 Windows 双击 `启动完整系统.bat`，访问 [本地演示](http://127.0.0.1:5030/)。首次启动会安装 Python 依赖，并创建示例管理员 `demo_admin`，密码为 `Concert5003!`。演示数据保存在 `concert-demo.sqlite3`，可用 DB Browser for SQLite 查看。课程录屏和并发结果对应上文的 MySQL 版。

## 文件索引

| 文件 | 用途 |
| --- | --- |
| `app.py`、`templates/site.html` | Flask 路由和页面 |
| `ticketing.py`、`db.py` | 票务事务和数据库连接 |
| `schema.sql`、`schema_sqlite.sql` | MySQL 与 SQLite 数据库定义 |
| `启动MySQL版.bat` | Windows 上启动 MySQL 课程版 |
| `local_demo.py`、`启动完整系统.bat` | 本地启动程序与 SQLite 补充演示入口 |
| `test_concurrency.py` | 并发与流程检查 |
| `build_report.py` | 报告源文件，安装 ReportLab 后可执行 `python build_report.py --output Group10-MySQL-report.pdf` 出稿 |

提交报告前补齐组员本科专业、实际贡献及演示视频链接。源码地址为 [ConcertTicketSystem](https://github.com/powder0504/ConcertTicketSystem)。`.env`、本地 SQLite 数据库和虚拟环境由 Git 忽略。
