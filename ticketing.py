from uuid import uuid4

from db import SQLITE, transaction


class Conflict(ValueError):
    pass


def lock_seat(cursor, seat_id):
    cursor.execute("SELECT id,show_id,tier FROM seats WHERE id=%s FOR UPDATE", (seat_id,))
    seat = cursor.fetchone()
    if seat is None:
        raise Conflict("Seat not found.")
    return seat


def reserve(user_id, seat_id):
    with transaction() as cursor:
        seat = lock_seat(cursor, seat_id)
        cursor.execute(
            "SELECT listed, starts_at > NOW() AS upcoming FROM shows WHERE id=%s FOR SHARE",
            (seat["show_id"],),
        )
        show = cursor.fetchone()
        if not (show["listed"] and show["upcoming"]):
            raise Conflict("This show is no longer accepting new orders.")
        cursor.execute(
            "UPDATE orders SET status='EXPIRED' WHERE active_seat=%s "
            "AND status='HELD' AND expires_at<=NOW()", (seat_id,),
        )
        cursor.execute("SELECT id FROM orders WHERE active_seat=%s FOR UPDATE", (seat_id,))
        if cursor.fetchone():
            raise Conflict("This seat is unavailable. Select another seat.")
        order_id = uuid4().hex
        cursor.execute(
            """INSERT INTO orders(id,user_id,seat_id,amount,expires_at)
               SELECT %s,%s,%s,t.price,LEAST(NOW()+INTERVAL 10 MINUTE,s.starts_at)
               FROM tiers t JOIN shows s ON s.id=t.show_id
               WHERE t.show_id=%s AND t.code=%s""",
            (order_id, user_id, seat_id, seat["show_id"], seat["tier"]),
        )
    return order_id


def change_order(user_id, order_id, action):
    expired = False
    with transaction() as cursor:
        cursor.execute("SELECT seat_id FROM orders WHERE id=%s AND user_id=%s", (order_id, user_id))
        order = cursor.fetchone()
        if order is None:
            raise Conflict("Order not found.")
        seat = lock_seat(cursor, order["seat_id"])
        cursor.execute(
            """SELECT o.status,o.expires_at<=NOW() AS expired,s.starts_at<=NOW() AS started
               FROM orders o JOIN shows s ON s.id=%s WHERE o.id=%s FOR UPDATE OF o""",
            (seat["show_id"], order_id),
        )
        order = cursor.fetchone()
        if action == "pay" and order["status"] == "HELD":
            expired = bool(order["expired"])
            new_status = "EXPIRED" if expired else "PAID"
        elif action == "refund" and order["status"] == "PAID" and not order["started"]:
            new_status = "REFUNDED"
        elif action == "cancel" and order["status"] == "HELD":
            # Both cancellation and timeout release an unpaid hold without a ledger entry.
            new_status = "EXPIRED"
        else:
            raise Conflict("This action is unavailable for the current order status.")
        cursor.execute("UPDATE orders SET status=%s WHERE id=%s", (new_status, order_id))
    if expired:
        raise Conflict("The hold expired and the seat was released.")


def expire_orders():
    with transaction() as cursor:
        cursor.execute("SELECT id,seat_id FROM orders WHERE status='HELD' AND expires_at<=NOW()")
        candidates = cursor.fetchall()
    count = 0
    for order in candidates:
        with transaction() as cursor:
            lock_seat(cursor, order["seat_id"])
            count += cursor.execute(
                "UPDATE orders SET status='EXPIRED' WHERE id=%s AND status='HELD' AND expires_at<=NOW()",
                (order["id"],),
            )
    return count


def publish(title, artist, venue, city, starts, tiers):
    with transaction() as cursor:
        if SQLITE:
            cursor.execute("INSERT INTO artists(name) VALUES(%s) ON CONFLICT(name) DO NOTHING", (artist,))
            cursor.execute("SELECT id FROM artists WHERE name=%s", (artist,))
            artist_id = cursor.fetchone()["id"]
            cursor.execute("INSERT INTO venues(name,city) VALUES(%s,%s) ON CONFLICT(city,name) DO NOTHING",
                           (venue, city))
            cursor.execute("SELECT id FROM venues WHERE city=%s AND name=%s", (city, venue))
            venue_id = cursor.fetchone()["id"]
        else:
            cursor.execute(
                "INSERT INTO artists(name) VALUES(%s) ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)", (artist,),
            )
            artist_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO venues(name,city) VALUES(%s,%s) ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)",
                (venue, city),
            )
            venue_id = cursor.lastrowid
        cursor.execute(
            "INSERT INTO shows(title,artist_id,venue_id,starts_at) VALUES(%s,%s,%s,%s)",
            (title, artist_id, venue_id, starts.strftime("%Y-%m-%d %H:%M:%S")),
        )
        show_id = cursor.lastrowid
        for code, price, capacity in tiers:
            cursor.execute("INSERT INTO tiers VALUES(%s,%s,%s)", (show_id, code, str(price)))
            cursor.executemany(
                "INSERT INTO seats(show_id,tier,label) VALUES(%s,%s,%s)",
                [(show_id, code, f"{code}-{number:02}") for number in range(1, capacity + 1)],
            )
    return show_id
