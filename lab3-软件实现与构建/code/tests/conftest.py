"""测试公共夹具。"""

# pylint: disable=redefined-outer-name

from __future__ import annotations

import pytest

from ticketing.infrastructure.database import Database
from ticketing.infrastructure.db import connect, initialize


@pytest.fixture
def conn(tmp_path):
    """已建表的临时数据库连接。"""
    connection = connect(tmp_path / "test.db")
    initialize(connection)
    yield connection
    connection.close()


@pytest.fixture
def database(conn):
    """事务管理器。"""
    return Database(conn)
