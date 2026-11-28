"""事务管理的单元测试。"""

from __future__ import annotations

import pytest


def count_orgs(conn) -> int:
    return conn.execute("SELECT COUNT(*) FROM organizations").fetchone()[0]


def insert_org(conn, name: str) -> None:
    conn.execute("INSERT INTO organizations (name) VALUES (?)", (name,))


def test_commit_persists_changes(conn, database):
    with database.transaction():
        insert_org(conn, "星野文化")

    assert count_orgs(conn) == 1


def test_exception_rolls_back(conn, database):
    with pytest.raises(RuntimeError):
        with database.transaction():
            insert_org(conn, "星野文化")
            raise RuntimeError("失败")

    assert count_orgs(conn) == 0


def test_nested_transaction_commits_once(conn, database):
    with database.transaction():
        insert_org(conn, "A")
        with database.transaction():
            insert_org(conn, "B")

    assert count_orgs(conn) == 2


def test_inner_failure_rolls_back_everything(conn, database):
    with pytest.raises(RuntimeError):
        with database.transaction():
            insert_org(conn, "A")
            with database.transaction():
                insert_org(conn, "B")
                raise RuntimeError("失败")

    assert count_orgs(conn) == 0
