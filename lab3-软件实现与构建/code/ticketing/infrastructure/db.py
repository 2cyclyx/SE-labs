"""SQLite 连接与建库。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def connect(db_path: str | Path) -> sqlite3.Connection:
    """打开连接。

    isolation_level=None 表示自动提交，事务由上层在需要时用
    ``BEGIN IMMEDIATE`` 显式开启，便于把事务边界放在应用服务层。
    """
    conn = sqlite3.connect(str(db_path), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def initialize(conn: sqlite3.Connection) -> None:
    """按 schema.sql 建表建索引，可重复执行。"""
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
