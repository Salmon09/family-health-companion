"""Tiny SQLite layer. JSON columns hold lists so the schema stays simple."""
import json
import os
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    relation TEXT DEFAULT '',
    age INTEGER,
    vegetarian INTEGER DEFAULT 1,
    diet_tags TEXT DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
    filename TEXT,
    summary_json TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    kind TEXT DEFAULT 'other',
    due_date TEXT,
    time_of_day TEXT,
    repeat TEXT DEFAULT 'none',
    done INTEGER DEFAULT 0
);
"""


def db_path() -> str:
    return os.environ.get("DATABASE_PATH", "health_companion.db")


@contextmanager
def connect():
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as c:
        c.executescript(SCHEMA)


def row_to_member(r: sqlite3.Row) -> dict:
    return {
        "id": r["id"],
        "name": r["name"],
        "relation": r["relation"],
        "age": r["age"],
        "vegetarian": bool(r["vegetarian"]),
        "diet_tags": json.loads(r["diet_tags"] or "[]"),
    }


def row_to_reminder(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["done"] = bool(d["done"])
    return d
