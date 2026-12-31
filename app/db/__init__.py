"""Data-access layer: connection helper, schema and transactions."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import current_app, g

SCHEMA = os.path.join(os.path.dirname(__file__), "schema.sql")


def connect(path):
    # isolation_level=None -> we control transactions explicitly (BEGIN IMMEDIATE)
    conn = sqlite3.connect(path, isolation_level=None, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = connect(path)
    with open(SCHEMA, encoding="utf8") as f:
        conn.executescript(f.read())
    conn.close()


@contextmanager
def transaction(db):
    """Write transaction. BEGIN IMMEDIATE takes the write lock up front, so two
    concurrent bookings of the last place cannot both pass the capacity check."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    else:
        db.execute("COMMIT")


IST = ZoneInfo("Asia/Kolkata")


def now_dt():
    """Current India time (naive). Servers usually run in UTC, which would put 'today' 5.5 h behind."""
    return datetime.now(IST).replace(tzinfo=None)


def today():
    return now_dt().date().isoformat()


def now():
    return now_dt().isoformat(timespec="microseconds")
