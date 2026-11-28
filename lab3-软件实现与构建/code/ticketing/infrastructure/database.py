"""事务边界管理。

服务层用 ``with database.transaction():`` 包住一次完整用例。
支持重入：外层事务内调用另一个也会开事务的服务时，只有最外层真正
提交或回滚，避免 SQLite 的嵌套 BEGIN 报错。
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator


class Database:
    """持有连接，并提供可重入的事务上下文。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self._depth = 0

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """开启写事务；嵌套调用只计数，不重复 BEGIN。"""
        outermost = self._depth == 0
        if outermost:
            self.conn.execute("BEGIN IMMEDIATE")
        self._depth += 1
        try:
            yield
        except Exception:
            self._depth -= 1
            if outermost:
                self.conn.execute("ROLLBACK")
            raise
        self._depth -= 1
        if outermost:
            self.conn.execute("COMMIT")
