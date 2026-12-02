# 现场票务 · DSC5003 Group 10

基于 Flask 与 MySQL 的演唱会票务课程项目。观众可按城市和关键词筛选演出、收藏、选座、取消待支付订单、模拟支付和退票。管理员可发布场次、编辑演出名称、上下架，查看座位库存、每日营收与交易流水。

双击 `打开演示.html` 可立即体验演出搜索、选座、模拟支付、退票和营收样例。离线演示使用浏览器内的临时数据。正式系统启动后访问 Flask 地址，`templates/site.html` 由 Flask 渲染。

## Windows 双击启动完整系统（SQLite）

1. 在资源管理器中进入 `ConcertTicketSystem` 文件夹，找到并双击 `启动完整系统.bat`。第一次会创建 Python 虚拟环境、下载依赖，然后自动建立数据库和演示场次。保持弹出的命令窗口打开。
2. 浏览器会打开 `http://127.0.0.1:5030/`。若浏览器没有自动打开，把地址复制到地址栏后回车。
3. 右上角点 **注册**，输入一个新用户名和至少八位的密码。注册后在 **登录** 页输入刚创建的账号。
4. 点 **演出**，选一场演出的 **查看座位**，点击带价格的座位。系统会进入 **我的订单**。点 **模拟支付**，然后可以点 **模拟退票**。
5. 要查看后台，先在顶部点 **退出**，再点 **登录**。用户名输入 `demo_admin`，密码输入 `Concert5003!`。进入 **管理后台** 后可查看刚才的支付和退款流水，也可填写未来开演时间、票价和座位数来发布场次。
6. 体验结束后关闭命令窗口。下次双击同一脚本，账号、订单和流水会从同目录的 `concert-demo.sqlite3` 重新加载。

SQLite 随 Python 提供。首次安装 Python 库需要网络。从项目目录运行 `python local_demo.py` 也可以启动 SQLite 版，前提是当前 Python 环境已安装 `requirements.txt`。5030 端口占用时，可以在项目目录运行 ` .\.venv\Scripts\python.exe local_demo.py --port 5031`，再访问对应端口。

本地版使用 SQLite 的写事务和唯一索引维护单座位唯一占用。课程报告中的 InnoDB 行锁与并发数据来自以下 MySQL 模式。

更新后重新双击启动脚本即可补充收藏表和九场演示演出。使用 MySQL 时，先重新执行下方的 `init-db` 和 `seed-demo`。两种模式都会保留现有账号、订单与交易流水。

## 课程项目启动（MySQL）

需要 Python 3.10+ 与 MySQL 8.0.16+。在 MySQL 中创建独立数据库并为项目配置账号。使用 MySQL 管理员运行以下示例，并替换示例密码。

```sql
CREATE DATABASE concert_ticket CHARACTER SET utf8mb4;
CREATE USER 'concert_app'@'localhost' IDENTIFIED BY 'replace-with-your-password';
GRANT ALL PRIVILEGES ON concert_ticket.* TO 'concert_app'@'localhost';
```

进入本目录后运行（PowerShell）。

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

编辑 `.env` 填入数据库密码。可使用 `python -c "import secrets; print(secrets.token_hex(32))"` 生成 `SECRET_KEY`。未配置时应用启动会生成临时密钥，重启后会话失效。

```powershell
.\.venv\Scripts\python -m flask --app app init-db
.\.venv\Scripts\python -m flask --app app seed-demo
.\.venv\Scripts\python -m flask --app app create-admin group10_admin
.\.venv\Scripts\python -m flask --app app run
```

浏览器打开本地 Flask 服务（127.0.0.1:5000）。观众账号通过网页注册。管理员密码由命令交互设置。初始化可以重复执行。种子脚本按当天生成未来场次，同日重复运行保留原有场次。所有业务时间使用 UTC+8。

## 代码与数据库

| 文件 | 职责 |
| --- | --- |
| `app.py` | HTTP 路由、会话鉴权、表单校验、管理命令 |
| `templates/site.html` | 搜索、可视化选座、个人订单、后台 |
| `ticketing.py` | 发布场次、抢座事务、支付、退款、超时回收 |
| `db.py` | MySQL 连接、事务生命周期、建库对象初始化 |
| `schema.sql` | 9 张表、财务视图、2 个流水触发器 |
| `test_concurrency.py` | 独立并发客户端、订单及 HTTP 集成验证 |

座位事务先按主键锁定座位，再读取或修改订单。生成列上的唯一索引保证同一座位只对应一张待支付或已支付订单。选座页根据截止时间显示可用状态，重订时事务会回收已超时占位。也可以用任务计划定期执行 `python -m flask --app app expire-orders`，批量落库超时状态。软下架会停止新订票，已锁定订单仍可在截止前支付，已付款订单可在开演前退票。

## 验证

在独立测试库初始化后运行。每次运行会新增可识别的合成用户和场次，供复查 SQL 和流水。

```powershell
.\.venv\Scripts\python test_concurrency.py --workers 10
.\.venv\Scripts\python test_concurrency.py --workers 25
.\.venv\Scripts\python test_concurrency.py --workers 50
```

脚本检查单座位胜者数量、跨账号操作、重复退款、退款后重订、超时释放、流水与财务核算、用户与管理员的页面权限、下架及查座索引。计时包含每个线程建立独立 MySQL 连接和等待行锁的时间。

## 5–8 分钟录屏提纲

1. 0:00–0:45，介绍 Group 10、项目目标及普通观众和管理员角色。
2. 0:45–2:15，注册登录，按城市或艺人筛选场次并选座。
3. 2:15–3:30，模拟支付、展示已售座位，再退票并刷新座位。
4. 3:30–4:45，管理员发布场次，查看每日营收与交易流水，然后下架演示场次。
5. 4:45–6:30，展示并发脚本输出、生成列唯一索引、触发器和 EXPLAIN。

课程提交还需要可访问的在线代码仓库与演示视频链接，并将两者填写到最终 PDF。报告中的本科专业及个人贡献按成员实际情况补录。

修改 `build_report.py` 后，可另外安装 ReportLab 并执行 `python build_report.py` 重新生成 PDF。Windows 默认使用微软雅黑，其他平台可通过 `--font` 指定支持中文的 TrueType 字体。
