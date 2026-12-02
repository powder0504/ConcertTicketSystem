"""Connection and transaction boundary, adapted from the railway project."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
SQLITE = os.getenv("DB_ENGINE", "").lower() == "sqlite"
IntegrityError = sqlite3.IntegrityError if SQLITE else pymysql.err.IntegrityError
OperationalError = sqlite3.OperationalError if SQLITE else pymysql.err.OperationalError


class SQLiteCursor:
    """Adapt placeholders and MySQL time/locking syntax used by shared queries."""

    def __init__(self, cursor):
        self.cursor = cursor

    def execute(self, sql, args=()):
        sql = sql.replace("%s", "?").replace(" FOR UPDATE OF o", "")
        sql = sql.replace(" FOR UPDATE", "").replace(" FOR SHARE", "")
        sql = sql.replace("NOW()+INTERVAL 10 MINUTE", "datetime(NOW(), '+10 minutes')")
        return self.cursor.execute(sql, args).rowcount

    def executemany(self, sql, args):
        return self.cursor.executemany(sql.replace("%s", "?"), args)

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()


def connect_sqlite():
    path = os.getenv("SQLITE_PATH") or ROOT / "concert-demo.sqlite3"
    conn = sqlite3.connect(path, timeout=20)
    conn.row_factory = lambda cursor, row: dict(zip((column[0] for column in cursor.description), row))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.create_function("NOW", 0, lambda: datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S"))
    conn.create_function("LEAST", 2, min)
    conn.create_function("LOCATE", 2, lambda needle, value: value.casefold().find(needle.casefold()) + 1)
    return conn


@contextmanager
def transaction(write=True):
    if SQLITE:
        connection = connect_sqlite()
        try:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield SQLiteCursor(connection.cursor())
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()
        return
    connection = pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "concert_app"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "concert_ticket"),
        charset="utf8mb4", cursorclass=DictCursor, connect_timeout=5,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET time_zone = '+08:00'")
            yield cursor
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize():
    if SQLITE:
        connection = connect_sqlite()
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript((ROOT / "schema_sqlite.sql").read_text(encoding="utf-8"))
        finally:
            connection.close()
        return
    with transaction() as cursor:
        cursor.execute("SHOW TRIGGERS")
        existing = {row["Trigger"] for row in cursor.fetchall()}
        for statement in (ROOT / "schema.sql").read_text(encoding="utf-8").split(";"):
            statement = statement.strip()
            if not statement:
                continue
            if statement.startswith("CREATE TRIGGER") and statement.split()[2] in existing:
                continue
            cursor.execute(statement)
