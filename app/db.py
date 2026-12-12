"""Minimal SQLite state store for snapshots, paper overrides, and chat threads."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from typing import Any

from app import config


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


class SchoolDB:
    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path or config.DB_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_overrides (
                    assignment_key TEXT PRIMARY KEY,
                    course_short TEXT NOT NULL,
                    title TEXT NOT NULL,
                    confirmed_by TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS threads (
                    id TEXT PRIMARY KEY,
                    owner_role TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thread_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def save_snapshot(self, payload: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO snapshots (created_at, payload_json) VALUES (?, ?)",
                (utc_now(), json.dumps(payload)),
            )

    def latest_snapshot(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM snapshots ORDER BY id DESC LIMIT 1").fetchone()
            return json.loads(row["payload_json"]) if row else None

    def set_paper_override(self, assignment_key: str, course_short: str, title: str, confirmed_by: str, note: str = "") -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO paper_overrides (assignment_key, course_short, title, confirmed_by, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(assignment_key) DO UPDATE SET
                    confirmed_by=excluded.confirmed_by,
                    note=excluded.note,
                    created_at=excluded.created_at
                """,
                (assignment_key, course_short, title, confirmed_by, note, utc_now()),
            )

    def get_paper_overrides(self) -> dict[str, dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM paper_overrides").fetchall()
            return {r["assignment_key"]: dict(r) for r in rows}
