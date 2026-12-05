"""Build the course PDF with ReportLab and a TrueType font."""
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

VIDEO_URL = "https://portland-my.sharepoint.com/personal/ruifu8-c_my_cityu_edu_hk/_layouts/15/stream.aspx?id=%2Fpersonal%2Fruifu8%2Dc%5Fmy%5Fcityu%5Fedu%5Fhk%2FDocuments%2FDSC5003%5FGroup10%2Emp4&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJPbmVEcml2ZUZvckJ1c2luZXNzIiwicmVmZXJyYWxQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXciLCJyZWZlcnJhbFZpZXciOiJNeUZpbGVzTGlua0NvcHkifX0&ga=1&share=cQov0BdPkG%2DIQoENqBooPC3XEgUB4IDrtcSyi%2DOElKjL1c6Czg&referrer=StreamWebApp%2EWeb&referrerScenario=AddressBarCopied%2Eview%2E0f89352c%2De28d%2D4f7d%2D8f68%2Df886522348a1"


def build(font, destination=None):
    pdfmetrics.registerFont(TTFont("ReportText", font, subfontIndex=0))
    ink = colors.HexColor("#17283B")
    rule = colors.HexColor("#CCD7E3")
    styles = {
        name: ParagraphStyle(name, fontName="ReportText", fontSize=size, leading=leading,
                             textColor=ink, alignment=TA_LEFT, spaceAfter=after)
        for name, size, leading, after in [
            ("title", 25, 32, 13), ("heading", 14, 20, 6), ("body", 10.5, 15, 7),
            ("meta", 9.5, 13, 5), ("cell", 9.5, 13, 0),
        ]
    }
    story = []

    def write(text, style="body"):
        story.append(Paragraph(escape(text), styles[style]))

    def table(rows, widths):
        cells = [[value if isinstance(value, Paragraph) else Paragraph(escape(value), styles["cell"])
                  for value in row] for row in rows]
        widget = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
        widget.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2EAF3")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FA")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, rule),
            ("LINEBELOW", (0, -1), (-1, -1), 0.6, rule),
        ]))
        story.extend([widget, Spacer(1, 12)])

    write("Concert Ticket Booking System", "title")
    write("DSC5003 Storing and Retrieving Data  |  C61  |  Group 10", "meta")
    write("Track 1  |  Database Application Development  |  Flask and MySQL 8.0", "meta")
    write("1  Project Overview", "heading")
    write("Concert ticketing requires accurate seat availability when several customers request the same seat. This system supports search, seat selection, simulated payments and refunds, and show administration. The database preserves order history and records financial events by transaction date.")
    write("2  Team and Contributions", "heading")
    table([("Team member", "Student No.", "Contribution"),
           ("Peidong Gan", "60997167", "Led system design and development. Implemented the Flask application, MySQL schema, booking transactions, and financial reporting. Coordinated concurrency testing and integrated the report."),
           ("Xingyu Chen", "60832373", "Defined requirements and documented the customer workflow."),
           ("Rui Fu", "60240017", "Reviewed the relational design and prepared SQL queries for the demonstration."),
           ("Siyu Liu", "60740903", "Tested booking, cancellation, refunds, and administrator permissions. Helped record concurrency results."),
           ("Yuxuan Zhang", "61048132", "Coordinated the video demonstration and checked the README and submission materials.")],
          [110, 78, 311])
    write("3  Architecture", "heading")
    table([("Client", "Web layer", "Transaction logic", "Database"),
           ("Browser forms and Jinja templates", "Flask routes, sessions and CSRF",
            "Reservations, payments, refunds and publishing", "MySQL InnoDB via PyMySQL")], [120, 120, 130, 129])
    write("MySQL 8.0 is the primary database. schema.sql defines the tables, indexes, revenue view, and payment and refund triggers. The coursework demonstration and concurrency experiments use MySQL.")

    story.append(PageBreak())
    write("Database Design", "title")
    write("4  Entity Relationships", "heading")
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
        diagram.add(String(x + 33, y + 7, label, fontName="ReportText",
                           fontSize=8, textAnchor="middle", fillColor=ink))
    story.append(diagram)
    table([("Parent entities", "Cardinality", "Foreign keys and constraints"),
           ("artists / venues", "1 to many each", "shows.artist_id / shows.venue_id"),
           ("shows", "1 to many", "tiers.show_id"),
           ("tiers", "1 to many", "seats.(show_id, tier) references tiers.(show_id, code)"),
           ("seats / users", "1 to many each", "orders.seat_id / orders.user_id"),
           ("orders", "1 to 0–2", "transactions.order_id, at most one event of each type"),
           ("users / shows", "1 to many each", "favorites uses a composite primary key")],
          [137, 94, 268])
    write("Artists and venues are stored separately from shows. Prices depend on the show and tier. The reservation amount preserves the price at booking, and transaction amounts record individual financial events. MySQL derives active_seat from the order state and seat identifier.")
    write("5  Order States and Consistency", "heading")
    table([("Transition", "Condition", "Seat and ledger effect"),
           ("New to HELD", "Listed show, available seat", "Hold lasts up to ten minutes and ends by showtime"),
           ("HELD to PAID", "Owner pays before expiry", "Retain allocation and record PAY"),
           ("PAID to REFUNDED", "Owner refunds before showtime", "Release seat and record REFUND"),
           ("HELD to EXPIRED", "Timeout or cancellation", "Release seat without a financial entry")],
          [144, 144, 211])
    write("Reservation and order updates lock the seat first. FOR UPDATE serializes competing requests for the same seat. UNIQUE(active_seat) enforces one active order per seat. Publishing a show inserts its seats in the same transaction. Unlisting stops new reservations and preserves order history.")
    write("The revenue view groups ledger entries by show and transaction date. Net revenue equals payments less refunds. A refund on a later date reduces net revenue on the refund date.")

    story.append(PageBreak())
    write("Queries and Evaluation", "title")
    write("6  Queries and Indexes", "heading")
    table([("Query", "SQL and access path"),
           ("Active seat", "SELECT id FROM orders WHERE active_seat = ?. Unique-index lookup."),
           ("Order history", "Filter by user_id and sort by created_at and id. user_history indexes the user and creation time."),
           ("Expired holds", "Filter by HELD status and expires_at <= NOW(). expiry_scan supports equality and range filters."),
           ("Daily revenue", "SELECT * FROM daily_revenue WHERE show_id = ?. The view joins the ledger, orders and seats.")],
          [112, 387])
    write("The listing query uses publication status and show time to narrow the candidate set. Title, artist and city substring filters evaluate LOCATE on those candidates.")
    write("7  Experimental Setup and Results", "heading")
    write("The tests ran on Windows with Python 3.12 and MySQL 8.0.46. Each run used synthetic users synchronized at a barrier to request one seat. Latency includes connection setup and transaction waiting. The 95th percentile uses the nearest-rank method.")
    table([("Threads", "Successes", "Conflicts", "Median (ms)", "P95 (ms)"),
           ("10", "1", "9", "364.64", "373.40"),
           ("25", "1", "24", "863.04", "909.83"),
           ("50", "1", "49", "1719.86", "1804.89")], [86, 81, 81, 130, 121])
    write("Each run also checked order ownership, duplicate refunds, ledger entries, rebooking, expiry, access permissions, and unlisting. EXPLAIN reported const access through active_seat with one estimated row.")
    write("Each concurrency level was measured once against one contested seat. These observations establish behavior under that workload. Estimating deployment capacity would require repeated trials and mixed workloads.")

    story.append(PageBreak())
    write("Design Discussion and Submission", "title")
    write("8  Design Decisions", "heading")
    write("The reference railway system represents occupancy across journey segments. For a concert, a seat has a single allocation per show. Locking the seat row allows independent seats to be handled concurrently and supports a direct uniqueness constraint.")
    write("The payment trigger runs when an order changes from HELD to PAID. Reporting by ledger date preserves the original payment date when a refund is issued later.")
    write("Payments and refunds are simulated. Expired holds can be released when a seat is rebooked or through the command-line expiry routine.")
    write("SQLite provides a supplementary local demonstration via start-sqlite.bat. The application stores demonstration data in concert-demo.sqlite3. The coursework implementation and reported experiments use MySQL.")
    write("9  Project References", "heading")
    write("Railway Station Ticketing System Design Report and accompanying Flask/MySQL source code. The project adapted the connection factory and transaction boundaries.")
    write("Concert Ticket Booking System Design Report. The implementation refines the inventory model, trigger conditions and revenue accounting described in the design.")
    write("DSC5003 Project Requirements and Group 10 Team Proposal. These documents inform the submission structure and team roster.")
    write("10  Submission Materials", "heading")
    video = Paragraph(f'<link href="{escape(VIDEO_URL)}"><u>Watch the Group 10 demonstration</u></link>',
                      styles["cell"])
    table([("Deliverable", "Access"),
           ("Source repository", "https://github.com/powder0504/ConcertTicketSystem"),
           ("Reproduction guide", "ConcertTicketSystem/README.md"),
           ("Demonstration video", video)], [150, 349])

    def footer(canvas, doc):
        canvas.setStrokeColor(rule)
        canvas.setLineWidth(0.6)
        canvas.line(48, 43, A4[0] - 48, 43)
        canvas.setFont("ReportText", 9)
        canvas.setFillColor(ink)
        canvas.drawString(48, 29, "DSC5003  /  Group 10")
        canvas.drawRightString(A4[0] - 48, 29, str(doc.page))

    destination = destination or Path(__file__).with_name("Group10-Submission-report.pdf")
    SimpleDocTemplate(str(destination), pagesize=A4, leftMargin=42, rightMargin=42,
                      topMargin=42, bottomMargin=48, title="Concert Ticket Booking System",
                      author="DSC5003 Group 10").build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", default="C:/Windows/Fonts/arial.ttf")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    build(args.font, args.output)
