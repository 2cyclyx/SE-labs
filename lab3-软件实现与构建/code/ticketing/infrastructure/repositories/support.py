"""检票授权、通知与操作日志仓储。"""

from __future__ import annotations

import sqlite3

from ticketing.domain.enums import (
    NotificationChannel,
    NotificationStatus,
    NotificationType,
    VerifierStatus,
)
from ticketing.domain.support import Notification, OperationLog, SessionVerifier
from ticketing.infrastructure.repositories.mapping import to_datetime, to_text


class VerifierRepository:
    """检票授权表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, verifier: SessionVerifier) -> int:
        cursor = self._conn.execute(
            """INSERT INTO session_verifiers
               (user_id, session_id, invite_token, status, expire_at)
               VALUES (?, ?, ?, ?, ?)""",
            (
                verifier.user_id,
                verifier.session_id,
                verifier.invite_token,
                verifier.status.value,
                to_text(verifier.expire_at),
            ),
        )
        verifier.verifier_id = int(cursor.lastrowid)
        return verifier.verifier_id

    def update(self, verifier: SessionVerifier) -> None:
        self._conn.execute(
            "UPDATE session_verifiers SET status = ?, expire_at = ? WHERE verifier_id = ?",
            (verifier.status.value, to_text(verifier.expire_at), verifier.verifier_id),
        )

    def find(self, user_id: int, session_id: int) -> SessionVerifier | None:
        row = self._conn.execute(
            "SELECT * FROM session_verifiers WHERE user_id = ? AND session_id = ?",
            (user_id, session_id),
        ).fetchone()
        return self._to_entity(row) if row else None

    def find_by_token(self, token: str) -> SessionVerifier | None:
        row = self._conn.execute(
            "SELECT * FROM session_verifiers WHERE invite_token = ?", (token,)
        ).fetchone()
        return self._to_entity(row) if row else None

    def list_by_user(self, user_id: int) -> list[SessionVerifier]:
        rows = self._conn.execute(
            "SELECT * FROM session_verifiers WHERE user_id = ? ORDER BY verifier_id",
            (user_id,),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def list_by_session(self, session_id: int) -> list[SessionVerifier]:
        rows = self._conn.execute(
            "SELECT * FROM session_verifiers WHERE session_id = ? ORDER BY verifier_id",
            (session_id,),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> SessionVerifier:
        return SessionVerifier(
            user_id=row["user_id"],
            session_id=row["session_id"],
            invite_token=row["invite_token"],
            expire_at=to_datetime(row["expire_at"]),
            status=VerifierStatus(row["status"]),
            verifier_id=row["verifier_id"],
        )


class NotificationRepository:
    """通知表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, notification: Notification) -> int:
        cursor = self._conn.execute(
            """INSERT INTO notifications
               (user_id, type, target_id, channel, status, sent_at, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                notification.user_id,
                notification.type.value,
                notification.target_id,
                notification.channel.value,
                notification.status.value,
                to_text(notification.sent_at),
                to_text(notification.created_at),
            ),
        )
        notification.notify_id = int(cursor.lastrowid)
        return notification.notify_id

    def update(self, notification: Notification) -> None:
        self._conn.execute(
            "UPDATE notifications SET status = ?, sent_at = ? WHERE notify_id = ?",
            (
                notification.status.value,
                to_text(notification.sent_at),
                notification.notify_id,
            ),
        )

    def list_by_user(self, user_id: int) -> list[Notification]:
        rows = self._conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY notify_id DESC",
            (user_id,),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> Notification:
        return Notification(
            user_id=row["user_id"],
            type=NotificationType(row["type"]),
            channel=NotificationChannel(row["channel"]),
            target_id=row["target_id"],
            status=NotificationStatus(row["status"]),
            sent_at=to_datetime(row["sent_at"]),
            created_at=to_datetime(row["created_at"]),
            notify_id=row["notify_id"],
        )


class LogRepository:
    """操作日志表访问，只增不删。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, log: OperationLog) -> int:
        cursor = self._conn.execute(
            """INSERT INTO operation_logs
               (operator_id, action, target_type, target_id, result, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                log.operator_id,
                log.action,
                log.target_type,
                log.target_id,
                log.result,
                to_text(log.created_at),
            ),
        )
        log.log_id = int(cursor.lastrowid)
        return log.log_id

    def list_recent(self, limit: int = 100) -> list[OperationLog]:
        rows = self._conn.execute(
            "SELECT * FROM operation_logs ORDER BY log_id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> OperationLog:
        return OperationLog(
            action=row["action"],
            target_type=row["target_type"],
            operator_id=row["operator_id"],
            target_id=row["target_id"],
            result=row["result"],
            created_at=to_datetime(row["created_at"]),
            log_id=row["log_id"],
        )
