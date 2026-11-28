"""数据库结构的冒烟测试。"""

from __future__ import annotations

from ticketing.infrastructure.db import connect, initialize

EXPECTED_TABLES = {
    "organizations",
    "users",
    "activities",
    "sessions",
    "ticket_types",
    "registrations",
    "waitlist_entries",
    "session_verifiers",
    "notifications",
    "operation_logs",
}


def test_initialize_creates_all_tables(tmp_path):
    conn = connect(tmp_path / "test.db")
    initialize(conn)

    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    tables = {row["name"] for row in rows}

    assert EXPECTED_TABLES <= tables


def test_foreign_keys_enabled(tmp_path):
    conn = connect(tmp_path / "test.db")

    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_initialize_is_idempotent(tmp_path):
    conn = connect(tmp_path / "test.db")
    initialize(conn)
    initialize(conn)

    count = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0]
    assert count >= len(EXPECTED_TABLES)
