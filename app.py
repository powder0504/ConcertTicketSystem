import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import click
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import IntegrityError, OperationalError, SQLITE, initialize, transaction
from ticketing import Conflict, change_order, expire_orders, publish, reserve

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("SECURE_COOKIE") == "1",
    MAX_CONTENT_LENGTH=16384,
)
CHINA = timezone(timedelta(hours=8))


def query(sql, args=()):
    with transaction(write=False) as cursor:
        cursor.execute(sql, args)
        return cursor.fetchall()


@app.before_request
def csrf():
    if request.method == "POST":
        token = session.get("csrf")
        if not token or not hmac.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
            abort(400)


@app.context_processor
def form_context():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)
    return {"csrf": session["csrf"]}


def require(role=None):
    if "uid" not in session:
        abort(401)
    if role and session.get("role") != role:
        abort(403)
    return session["uid"]


@app.errorhandler(Conflict)
def conflict(error):
    return render_template("site.html", page="error", message=str(error)), 409


@app.errorhandler(OperationalError)
def unavailable(error):
    app.logger.error("Database request failed (%s)", error.args[0])
    return render_template("site.html", page="error", message="The database is temporarily unavailable. Please try again."), 503


@app.get("/")
def home():
    keyword = request.args.get("q", "").strip()[:120]
    city = request.args.get("city", "").strip()[:80]
    saved = request.args.get("saved") == "1"
    uid = require("USER") if saved else session.get("uid")
    shows = query(
        """SELECT s.id,s.title,s.starts_at,a.name AS artist,v.name AS venue,v.city,
                  (SELECT MIN(price) FROM tiers WHERE show_id=s.id) AS price,
                  EXISTS(SELECT 1 FROM favorites f WHERE f.show_id=s.id AND f.user_id=%s) AS saved
           FROM shows s JOIN artists a ON a.id=s.artist_id JOIN venues v ON v.id=s.venue_id
           WHERE s.listed=1 AND s.starts_at>NOW()
           AND (%s='' OR LOCATE(%s,s.title)>0 OR LOCATE(%s,a.name)>0 OR LOCATE(%s,v.city)>0)
           AND (%s='' OR v.city=%s)
           AND (%s=0 OR EXISTS(SELECT 1 FROM favorites f WHERE f.show_id=s.id AND f.user_id=%s))
           ORDER BY s.starts_at,s.id LIMIT 100""",
        (uid, keyword, keyword, keyword, keyword, city, city, saved, uid),
    )
    cities = query("""SELECT DISTINCT v.city FROM venues v JOIN shows s ON s.venue_id=v.id
                      WHERE s.listed=1 AND s.starts_at>NOW() ORDER BY v.city""")
    return render_template("site.html", page="home", shows=shows, keyword=keyword,
                           cities=cities, city=city, saved=saved)


@app.post("/shows/<int:show_id>/favorite")
def favorite(show_id):
    uid = require("USER")
    with transaction() as cursor:
        if request.form.get("remove") == "1":
            cursor.execute("DELETE FROM favorites WHERE user_id=%s AND show_id=%s", (uid, show_id))
        else:
            sql = """INSERT INTO favorites(user_id,show_id)
                     SELECT %s,id FROM shows WHERE id=%s AND listed=1 AND starts_at>NOW() """
            sql += ("ON CONFLICT(user_id,show_id) DO NOTHING" if SQLITE else
                    "ON DUPLICATE KEY UPDATE user_id=favorites.user_id")
            cursor.execute(sql, (uid, show_id))
    return redirect(url_for("home", saved=1) if request.form.get("saved") == "1" else url_for("home"))


@app.template_filter("show_time")
def show_time(value, pattern):
    return (datetime.fromisoformat(value) if isinstance(value, str) else value).strftime(pattern)


@app.route("/account/<mode>", methods=["GET", "POST"])
def account(mode):
    if mode not in {"login", "register"}:
        abort(404)
    if request.method == "GET":
        return render_template("site.html", page=mode)
    name = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    if not 3 <= len(name) <= 50 or not 8 <= len(password) <= 128:
        raise Conflict("Use 3 to 50 characters for the username and 8 to 128 for the password.")
    if mode == "register":
        try:
            with transaction() as cursor:
                cursor.execute("INSERT INTO users(username,password_hash) VALUES(%s,%s)",
                               (name, generate_password_hash(password)))
        except IntegrityError as error:
            raise Conflict("This username is already in use.") from error
        flash("Account created. Please sign in.")
        return redirect(url_for("account", mode="login"))
    users = query("SELECT * FROM users WHERE username=%s", (name,))
    if not users or not check_password_hash(users[0]["password_hash"], password):
        raise Conflict("Invalid username or password.")
    session.clear()
    session.update(uid=users[0]["id"], role=users[0]["role"], name=users[0]["username"])
    return redirect(url_for("admin" if session["role"] == "ADMIN" else "home"))


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.get("/shows/<int:show_id>")
def show(show_id):
    rows = query(
        """SELECT s.*,a.name AS artist,v.name AS venue,v.city FROM shows s
           JOIN artists a ON a.id=s.artist_id JOIN venues v ON v.id=s.venue_id
           WHERE s.id=%s AND s.listed=1 AND s.starts_at>NOW()""", (show_id,),
    )
    if not rows:
        abort(404)
    seats = query(
        """SELECT s.id,s.label,s.tier,t.price,
           CASE WHEN o.status='PAID' THEN 'Sold' WHEN o.expires_at>NOW() THEN 'Held'
           ELSE 'Available' END AS state
           FROM seats s JOIN tiers t ON (t.show_id,t.code)=(s.show_id,s.tier)
           LEFT JOIN orders o ON o.active_seat=s.id WHERE s.show_id=%s ORDER BY s.id""", (show_id,),
    )
    return render_template("site.html", page="show", show=rows[0], seats=seats)


@app.post("/seats/<int:seat_id>/reserve")
def book(seat_id):
    reserve(require("USER"), seat_id)
    flash("Seat held. Complete the simulated payment before the hold expires.")
    return redirect(url_for("orders"))


@app.get("/orders")
def orders():
    rows = query(
        """SELECT o.id,o.amount,o.expires_at,h.title,s.label,h.starts_at>NOW() AS upcoming,
                  CASE WHEN o.status='HELD' AND o.expires_at<=NOW() THEN 'EXPIRED' ELSE o.status END AS status
           FROM orders o JOIN seats s ON s.id=o.seat_id JOIN shows h ON h.id=s.show_id
           WHERE o.user_id=%s ORDER BY o.created_at DESC,o.id DESC LIMIT 100""",
        (require("USER"),),
    )
    return render_template("site.html", page="orders", orders=rows)


@app.post("/orders/<order_id>/<action>")
def update_order(order_id, action):
    if action not in {"pay", "refund", "cancel"}:
        abort(404)
    change_order(require("USER"), order_id, action)
    flash({"pay": "Simulated payment completed.", "refund": "Simulated refund completed.", "cancel": "Order canceled and seat released."}[action])
    return redirect(url_for("orders"))


@app.get("/admin")
def admin():
    require("ADMIN")
    return render_template("site.html", page="admin", shows=query(
        """SELECT h.id,h.title,h.starts_at,h.listed,h.starts_at>NOW() AS upcoming,
                  COUNT(s.id) AS capacity,
                  COUNT(CASE WHEN o.status='PAID' THEN 1 END) AS sold,
                  COUNT(CASE WHEN o.status='HELD' AND o.expires_at>NOW() THEN 1 END) AS held
           FROM shows h LEFT JOIN seats s ON s.show_id=h.id LEFT JOIN orders o ON o.active_seat=s.id
           GROUP BY h.id,h.title,h.starts_at,h.listed ORDER BY h.starts_at DESC,h.id DESC LIMIT 100"""
    ), revenue=query(
        """SELECT r.*,s.title FROM daily_revenue r JOIN shows s ON s.id=r.show_id
           ORDER BY trade_date DESC,show_id DESC LIMIT 100"""
    ), ledger=query(
        """SELECT t.*,u.username FROM transactions t JOIN orders o ON o.id=t.order_id
           JOIN users u ON u.id=o.user_id ORDER BY t.recorded_at DESC,t.id DESC LIMIT 100"""
    ))


@app.post("/admin/shows")
def add_show():
    require("ADMIN")
    fields = [request.form.get(key, "").strip() for key in ("title", "artist", "venue", "city")]
    if any(not 1 <= len(value) <= limit for value, limit in zip(fields, (120, 100, 100, 80))):
        raise Conflict("Enter a valid show title, artist, venue, and city.")
    try:
        starts = datetime.strptime(request.form.get("starts", ""), "%Y-%m-%dT%H:%M")
        tiers = [(code, Decimal(request.form[f"{code}_price"]), int(request.form[f"{code}_count"]))
                 for code in ("VIP", "A", "B")]
        if starts <= datetime.now(CHINA).replace(tzinfo=None) or any(
            not price.is_finite() or not 0 < price <= 999999 or price != round(price, 2)
            or not 1 <= count <= 60 for _, price, count in tiers
        ):
            raise ValueError
    except (ValueError, ArithmeticError, KeyError) as error:
        raise Conflict("Choose a future start time, valid prices, and 1 to 60 seats per tier.") from error
    try:
        publish(*fields, starts, tiers)
    except IntegrityError as error:
        raise Conflict("This venue already has a show at that time.") from error
    flash("Show and seats published.")
    return redirect(url_for("admin"))


@app.post("/admin/shows/<int:show_id>/unlist")
def unlist(show_id):
    require("ADMIN")
    with transaction() as cursor:
        cursor.execute("UPDATE shows SET listed=0 WHERE id=%s", (show_id,))
    return redirect(url_for("admin"))


@app.post("/admin/shows/<int:show_id>/update")
def update_show(show_id):
    require("ADMIN")
    title = request.form.get("title", "").strip()
    if not 1 <= len(title) <= 120:
        raise Conflict("Enter a show title of 1 to 120 characters.")
    with transaction() as cursor:
        cursor.execute("UPDATE shows SET title=%s WHERE id=%s", (title, show_id))
    flash("Show title saved.")
    return redirect(url_for("admin"))


@app.post("/admin/shows/<int:show_id>/relist")
def relist(show_id):
    require("ADMIN")
    with transaction() as cursor:
        if not cursor.execute("UPDATE shows SET listed=1 WHERE id=%s AND listed=0 AND starts_at>NOW()",
                              (show_id,)):
            raise Conflict("Only unlisted upcoming shows can be relisted.")
    flash("Show relisted.")
    return redirect(url_for("admin"))


@app.cli.command("init-db")
def init_db():
    initialize()
    click.echo("Schema initialized.")


@app.cli.command("create-admin")
@click.argument("username")
@click.password_option()
def create_admin(username, password):
    if not 3 <= len(username.strip()) <= 50 or not 8 <= len(password) <= 128:
        raise click.ClickException("Invalid username or password length.")
    with transaction() as cursor:
        cursor.execute("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'ADMIN')",
                       (username.strip(), generate_password_hash(password)))


def load_demo_shows():
    starts = datetime.now(CHINA).replace(tzinfo=None, hour=19, minute=30, second=0, microsecond=0)
    for days, title, artist, venue, city in [
        (14, "Night Frequency", "Tidal Radio", "Harbour Theatre", "Hong Kong"),
        (21, "City Echoes", "High Beam", "South Bank Concert Hall", "Shenzhen"),
        (28, "Aftertones", "Daylight Ensemble", "West Bank Arts Centre", "Guangzhou"),
        (17, "Wild Signals", "Stone Steps", "South Bank Concert Hall", "Shenzhen"),
        (24, "Letters in the Mist", "Fog Harbour Quartet", "Kowloon Arts Hall", "Hong Kong"),
        (31, "Cloud Drift", "Glass Sea", "West Bank Arts Centre", "Guangzhou"),
        (34, "Southern Breeze", "Green Isle Band", "Bay Concert Hall", "Zhuhai"),
        (38, "Sunset Parade", "Southern Train", "Seafront Theatre", "Macao"),
        (42, "Beyond the Islands", "Lighthouse Project", "Bay Concert Hall", "Zhuhai"),
    ]:
        if query(
            """SELECT s.id FROM shows s JOIN venues v ON v.id=s.venue_id
               WHERE s.title=%s AND v.name=%s AND v.city=%s AND s.starts_at>NOW() LIMIT 1""",
            (title, venue, city),
        ):
            continue
        try:
            publish(title, artist, venue, city, starts + timedelta(days=days),
                    [("VIP", 880, 8), ("A", 580, 12), ("B", 320, 16)])
        except IntegrityError as error:
            if SQLITE and "shows.venue_id, shows.starts_at" in str(error):
                continue
            if error.args[0] != 1062:
                raise


@app.cli.command("seed-demo")
def seed_demo():
    load_demo_shows()


@app.cli.command("expire-orders")
def expire():
    click.echo(f"Expired {expire_orders()} orders.")
