"""Integration check against an initialized MySQL schema with synthetic fixtures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from statistics import median
from threading import Barrier
from time import perf_counter
from uuid import uuid4

from app import app, query
from db import SQLITE, transaction
from ticketing import Conflict, change_order, expire_orders, publish, reserve


def run(workers):
    marker = uuid4().hex[:10]
    starts = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None) + timedelta(days=1)
    show_id = publish(f"Test {marker}", "Test Artist", f"Test {marker}", "Test City",
                      starts, [("A", 100, 2)])
    seats = query("SELECT id FROM seats WHERE show_id=%s ORDER BY id", (show_id,))
    seat_id, other_seat = [seat["id"] for seat in seats]
    with transaction() as cursor:
        users = []
        for index in range(workers):
            cursor.execute("INSERT INTO users(username,password_hash) VALUES(%s,'fixture')",
                           (f"test-{marker}-{index}",))
            users.append(cursor.lastrowid)
    barrier = Barrier(workers, timeout=20)

    def compete(user_id):
        barrier.wait()
        started = perf_counter()
        try:
            order_id = reserve(user_id, seat_id)
        except Conflict:
            order_id = None
        return user_id, order_id, (perf_counter() - started) * 1000

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(compete, users))
    winners = [(user, order) for user, order, _ in results if order]
    assert len(winners) == 1, winners
    user_id, order_id = winners[0]
    assert query("SELECT COUNT(*) AS n FROM orders WHERE seat_id=%s", (seat_id,))[0]["n"] == 1
    stranger = next(user for user in users if user != user_id)
    try:
        change_order(stranger, order_id, "pay")
    except Conflict:
        pass
    else:
        raise AssertionError("Cross-account payment accepted")
    change_order(user_id, order_id, "pay")
    change_order(user_id, order_id, "refund")
    try:
        change_order(user_id, order_id, "refund")
    except Conflict:
        pass
    else:
        raise AssertionError("Duplicate refund accepted")
    assert [row["kind"] for row in query(
        "SELECT kind FROM transactions WHERE order_id=%s ORDER BY id", (order_id,)
    )] == ["PAY", "REFUND"]
    finance = query("SELECT gross,refunds,net FROM daily_revenue WHERE show_id=%s", (show_id,))[0]
    assert finance == {"gross": 100, "refunds": 100, "net": 0}, finance
    replacement = reserve(stranger, seat_id)
    expired = reserve(user_id, other_seat)
    with transaction() as cursor:
        past = (starts - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("UPDATE orders SET expires_at=%s WHERE id IN (%s,%s)", (past, replacement, expired))
    assert expire_orders() >= 2
    assert reserve(stranger, other_seat)
    browser = app.test_client()
    assert browser.get("/").status_code == 200
    assert browser.get(f"/shows/{show_id}").status_code == 200
    assert browser.post("/logout").status_code == 400
    with browser.session_transaction() as state:
        state.update(uid=user_id, role="USER", csrf="test-token")
    assert browser.get("/orders").status_code == 200
    assert browser.get("/admin").status_code == 403
    with browser.session_transaction() as state:
        state["role"] = "ADMIN"
    assert browser.get("/admin").status_code == 200
    assert browser.post(f"/admin/shows/{show_id}/unlist", data={"csrf": "test-token"}).status_code == 302
    assert browser.get(f"/shows/{show_id}").status_code == 404
    timings = sorted(duration for _, _, duration in results)
    p95 = timings[(95 * len(timings) + 99) // 100 - 1]
    print(f"workers={workers} success=1 conflicts={workers-1} "
          f"median_ms={median(timings):.2f} p95_ms={p95:.2f}; lifecycle and HTTP checks passed")
    if SQLITE:
        plan = query("EXPLAIN QUERY PLAN SELECT id FROM orders WHERE active_seat=%s", (other_seat,))[0]
        assert "INDEX active_seat" in plan["detail"], plan
        print(plan["detail"])
    else:
        plan = query("EXPLAIN SELECT id FROM orders WHERE active_seat=%s", (other_seat,))[0]
        assert plan["key"] == "active_seat", plan
        print(f"active-seat lookup: access={plan['type']} key={plan['key']} rows={plan['rows']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(2, 101), default=50, metavar="2..100")
    args = parser.parse_args()
    run(args.workers)
