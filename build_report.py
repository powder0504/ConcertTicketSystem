"""Build the course PDF with ReportLab and a Chinese TrueType font."""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build(font, destination=None):
    pdfmetrics.registerFont(TTFont("Chinese", font, subfontIndex=0))
    ink = colors.HexColor("#192842")
    styles = {
        name: ParagraphStyle(name, fontName="Chinese", fontSize=size, leading=leading,
                             textColor=ink, wordWrap="CJK", alignment=TA_LEFT, spaceAfter=after)
        for name, size, leading, after in [
            ("title", 26, 35, 15), ("heading", 15, 22, 7), ("body", 10.5, 17.8, 9),
            ("cell", 9.5, 15, 0),
        ]
    }
    story = []

    def write(text, style="body"):
        story.append(Paragraph(escape(text), styles[style]))

    def table(rows, widths):
        cells = [[Paragraph(escape(value), styles["cell"]) for value in row] for row in rows]
        widget = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
        widget.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce7fa")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6fb")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#b3c5e0")),
        ]))
        story.extend([widget, Spacer(1, 12)])

    write("演唱会抢票管理系统", "title")
    write("DSC5003 Storing and Retrieving Data  |  C61  |  Group 10")
    write("Track 1 · 数据库应用开发 · Flask 与 MySQL 8.0")
    write("1  项目概述", "heading")
    write("热门演出的多个观众可能同时争抢同一座位。系统需要在显示余座的同时保护库存，在退款后重新开放座位，并让场馆方按交易日期追溯营收。应用面向观众及场馆票务管理员，覆盖演出检索、可视化选座、模拟支付、退票、发布与下架、财务查询。")
    write("2  小组信息与贡献", "heading")
    table([("组员", "本科专业", "个人贡献"),
           *[(name, "待成员确认", "待成员按实际工作确认") for name in
             ("Xingyu Chen", "Rui Fu", "Siyu Liu", "Peidong Gan", "Yuxuan Zhang")]],
          [146, 122, 231])
    write("姓名来自 Group 10 提案。提交前由成员确认本科专业、实际职责和可核验成果。")
    write("3  系统架构", "heading")
    table([("客户端", "Web 层", "事务服务", "持久化"),
           ("浏览器表单 / Jinja 页面", "Flask 路由 / 会话 / CSRF",
            "选座、支付、退款、发布", "PyMySQL / MySQL InnoDB")], [120, 120, 130, 129])
    write("Flask 通过 PyMySQL 连接 MySQL 8.0，业务表采用 InnoDB。schema.sql 定义表、索引、营收视图以及支付和退款触发器。课程功能演示与并发实验均使用 MySQL。")

    story.append(PageBreak())
    write("数据库设计", "title")
    write("4  实体关系及约束", "heading")
    diagram = Drawing(499, 99)
    nodes = {"artists": (0, 70), "venues": (0, 24), "shows": (82, 47),
             "tiers": (164, 47), "seats": (246, 47), "orders": (328, 47),
             "users": (328, 7), "transactions": (410, 47), "favorites": (164, 7)}
    for left, right in [("artists", "shows"), ("venues", "shows"), ("shows", "tiers"),
                        ("tiers", "seats"), ("seats", "orders"), ("orders", "transactions")]:
        x1, y1 = nodes[left]
        x2, y2 = nodes[right]
        diagram.add(Line(x1 + 66, y1 + 10, x2, y2 + 10, strokeColor=ink))
    diagram.add(Line(361, 27, 361, 47, strokeColor=ink))
    diagram.add(Line(328, 17, 230, 17, strokeColor=ink))
    diagram.add(Line(115, 47, 164, 17, strokeColor=ink))
    for label, (x, y) in nodes.items():
        diagram.add(Rect(x, y, 66, 20, rx=4, ry=4, fillColor=colors.HexColor("#eef3fd"),
                         strokeColor=colors.HexColor("#b3c5e0")))
        diagram.add(String(x + 33, y + 7, label, fontName="Chinese",
                           fontSize=8, textAnchor="middle", fillColor=ink))
    story.append(diagram)
    table([("父实体", "关系", "子实体及关联"),
           ("artists / venues", "各 1 → N", "shows.artist_id / shows.venue_id"),
           ("shows", "1 → N", "tiers.show_id"),
           ("tiers", "1 → N", "seats.(show_id, tier) → tiers.(show_id, code)"),
           ("seats / users", "各 1 → N", "orders.seat_id / orders.user_id"),
           ("orders", "1 → 0..2", "transactions.order_id，单订单每种流水至多一条"),
           ("users / shows", "各 1 → N", "favorites 的联合主键保证同一用户只收藏一次")],
          [137, 94, 268])
    write("艺人与场馆字典集中维护名称，场次引用两者。票价依赖完整的场次与档位键，座位只引用对应档位。核心业务实体按第三范式组织。订单金额保存成交快照，流水金额保存记账凭证，历史金额有独立业务含义。active_seat 是从订单状态及座位计算的生成列，由 MySQL 自动维护。")
    write("5  状态与一致性", "heading")
    table([("状态转换", "业务条件", "座位与流水"),
           ("创建 → HELD", "场次开售，座位可用", "占位不超过十分钟，且截止于开演"),
           ("HELD → PAID", "本人操作，尚未到期", "保留占位，触发 PAY"),
           ("PAID → REFUNDED", "本人操作，开演前", "释放座位，触发 REFUND"),
           ("HELD → EXPIRED", "超时或主动取消", "释放座位，无支付或退款流水")],
          [144, 144, 211])
    write("订票、支付、退款和定时回收统一先锁座位，再处理订单。同座位由 FOR UPDATE 串行化，UNIQUE(active_seat) 额外约束每个座位最多有一个有效占位。发布事务原子写入场次和全部座位。下架只停止新订票，保留订单与审计轨迹。")
    write("营收视图按演出和流水日期聚合。支付日确认销售额，退款日确认冲减，当日净额等于当日支付额减当日退款额。跨日退款可使退款日净额为负。")

    story.append(PageBreak())
    write("查询与评估", "title")
    write("6  关键查询和索引", "heading")
    table([("查询", "SQL 片段及访问路径"),
           ("有效占位", "SELECT id FROM orders WHERE active_seat = ?。唯一索引点查。"),
           ("个人订单", "WHERE o.user_id = ? ORDER BY o.created_at DESC, o.id DESC。user_history 支持用户过滤及时间前缀；同秒按 id 排序。"),
           ("超时扫描", "WHERE status='HELD' AND expires_at<=NOW()。expiry_scan 支持等值加范围。"),
           ("每日营收", "SELECT * FROM daily_revenue WHERE show_id = ?。流水与订单、座位关联，按场次及日期聚合。")],
          [112, 387])
    write("公开场次查询使用列出状态与开演时间索引进行候选过滤。标题、艺人和城市的 LOCATE 子串匹配需要逐个检查候选，演出规模扩大时可评估专用搜索索引。")
    write("7  实验设置与实测", "heading")
    write("Windows 本机，Python 3.12、MySQL 8.0.46。每组新建合成场次和用户，线程通过屏障同时请求同一个座位。单次耗时包含建连及等待数据库事务。P95 使用最近秩法。")
    table([("线程数", "成功", "冲突", "中位数（ms）", "P95（ms）"),
           ("10", "1", "9", "364.64", "373.40"),
           ("25", "1", "24", "863.04", "909.83"),
           ("50", "1", "49", "1719.86", "1804.89")], [86, 81, 81, 130, 121])
    write("三组均通过订单归属、重复退款、流水唯一性、退款重订、超时回收、页面权限与下架验证。EXPLAIN 对有效座位返回 const，使用 active_seat 索引，估计读取 1 行。")
    write("测试覆盖单热点座位，每个并发档位执行一轮。数据可以说明该条件下的正确性及响应成本，生产容量还需要多场次、多请求类型和重复采样。")

    story.append(PageBreak())
    write("实现取舍与提交资料", "title")
    write("8  难点与经验", "heading")
    write("铁路系统的位图表达一张座位跨多个运行区间的占用。演唱会座位在同一场次只对应一个占用权。采用逐座位行锁后，不同座位可独立处理，数据库可以直接约束活动订单的唯一性。")
    write("订单先占位后支付，因此支付触发器监听状态更新。若直接统计订单当前状态，跨日退款会改变历史展示。以流水日期为准保留了实际的记账轨迹。")
    write("支付和退款为内部模拟。场次发布时按档位生成座位，超时占位可在重订时释放，也可通过命令行批量回收。")
    write("补充演示采用 SQLite，便于在缺少 MySQL 服务的电脑上试用页面。双击启动完整系统.bat 即可运行，数据保存在 concert-demo.sqlite3。报告中的行锁验证和实验数据均来自 MySQL。")
    write("9  参考材料", "heading")
    write("火车站售票管理系统《设计报告》，项目内 23 页版本，及同目录 Flask / MySQL 源代码。复用其连接工厂与事务边界思路，重构演出域的数据模型和订单流程。")
    write("《演唱会抢票管理系统_设计报告》，用户提供的设计参考。本文按完成的程序修正触发时机、财务口径、库存模型和下架行为。")
    write("《5003项目要求》与《TeamForming_Group 10》，用于提交结构与小组信息。")
    write("10  提交链接", "heading")
    table([("交付物", "访问方式"),
           ("在线源码仓库", "https://github.com/powder0504/ConcertTicketSystem"),
           ("5–8 分钟演示视频", "待录制并填入可访问视频链接"),
           ("本地源码与复现说明", "ConcertTicketSystem/README.md")], [150, 349])

    def footer(canvas, doc):
        canvas.setFont("Chinese", 9)
        canvas.setFillColor(ink)
        canvas.drawString(48, 29, "DSC5003  /  Group 10")
        canvas.drawRightString(A4[0] - 48, 29, str(doc.page))

    destination = destination or Path(__file__).with_name("Group10-report.pdf")
    SimpleDocTemplate(str(destination), pagesize=A4, leftMargin=42, rightMargin=42,
                      topMargin=42, bottomMargin=48, title="演唱会抢票管理系统",
                      author="DSC5003 Group 10").build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", default="C:/Windows/Fonts/msyh.ttc")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    build(args.font, args.output)
