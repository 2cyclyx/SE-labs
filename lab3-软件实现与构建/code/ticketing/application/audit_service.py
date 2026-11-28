"""操作日志服务。"""

from __future__ import annotations

from ticketing.clock import Clock
from ticketing.domain.support import OperationLog
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import LogRepository


class AuditService:
    """记录与查询关键操作。日志只增不删，因此不提供修改与删除方法。"""

    def __init__(self, database: Database, logs: LogRepository, clock: Clock) -> None:
        self._database = database
        self._logs = logs
        self._clock = clock

    def record(
        self,
        operator_id: int | None,
        action: str,
        target_type: str,
        target_id: int | None = None,
        result: str = "SUCCESS",
    ) -> None:
        """写入一条操作日志。"""
        with self._database.transaction():
            self._logs.add(
                OperationLog(
                    action=action,
                    target_type=target_type,
                    operator_id=operator_id,
                    target_id=target_id,
                    result=result,
                    created_at=self._clock.now(),
                )
            )

    def recent(self, limit: int = 100) -> list[OperationLog]:
        """最近的操作记录，按时间倒序。"""
        return self._logs.list_recent(limit)
