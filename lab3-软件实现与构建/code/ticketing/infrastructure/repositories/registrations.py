"""报名与候补仓储。"""

from __future__ import annotations

import sqlite3

from ticketing.domain.enums import RegistrationStatus, WaitlistStatus
from ticketing.domain.registration import Registration, WaitlistEntry
from ticketing.infrastructure.repositories.mapping import to_datetime, to_text

ACTIVE_STATUSES = (
    RegistrationStatus.CONFIRMED.value,
    RegistrationStatus.CHECKED_IN.value,
)


class RegistrationRepository:
    """报名表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, registration: Registration) -> int:
        cursor = self._conn.execute(
            """INSERT INTO registrations
               (user_id, session_id, ticket_type_id, status, created_at,
                checked_in_at, checked_in_by, cancelled_at, request_no)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                registration.user_id,
                registration.session_id,
                registration.ticket_type_id,
                registration.status.value,
                to_text(registration.created_at),
                to_text(registration.checked_in_at),
                registration.checked_in_by,
                to_text(registration.cancelled_at),
                registration.request_no,
            ),
        )
        registration.reg_id = int(cursor.lastrowid)
        return registration.reg_id

    def update(self, registration: Registration) -> None:
        self._conn.execute(
            """UPDATE registrations
               SET status = ?, checked_in_at = ?, checked_in_by = ?, cancelled_at = ?
               WHERE reg_id = ?""",
            (
                registration.status.value,
                to_text(registration.checked_in_at),
                registration.checked_in_by,
                to_text(registration.cancelled_at),
                registration.reg_id,
            ),
        )

    def get(self, reg_id: int) -> Registration | None:
        row = self._conn.execute(
            "SELECT * FROM registrations WHERE reg_id = ?", (reg_id,)
        ).fetchone()
        return self._to_entity(row) if row else None

    def find_active(self, user_id: int, session_id: int) -> Registration | None:
        """同一用户在同一场次的有效报名。"""
        row = self._conn.execute(
            """SELECT * FROM registrations
               WHERE user_id = ? AND session_id = ? AND status IN (?, ?)""",
            (user_id, session_id, *ACTIVE_STATUSES),
        ).fetchone()
        return self._to_entity(row) if row else None

    def find_by_request_no(self, request_no: str) -> Registration | None:
        """按幂等号查已处理的请求。"""
        row = self._conn.execute(
            "SELECT * FROM registrations WHERE request_no = ?", (request_no,)
        ).fetchone()
        return self._to_entity(row) if row else None

    def count_active_for_ticket(self, ticket_type_id: int) -> int:
        """某票种当前占用的名额数。"""
        row = self._conn.execute(
            """SELECT COUNT(*) AS n FROM registrations
               WHERE ticket_type_id = ? AND status IN (?, ?)""",
            (ticket_type_id, *ACTIVE_STATUSES),
        ).fetchone()
        return int(row["n"])

    def find_last_cancelled(self, user_id: int, session_id: int) -> Registration | None:
        """最近一次取消的报名，用于 24 小时冷却判断。"""
        row = self._conn.execute(
            """SELECT * FROM registrations
               WHERE user_id = ? AND session_id = ? AND status = ?
               ORDER BY cancelled_at DESC LIMIT 1""",
            (user_id, session_id, RegistrationStatus.CANCELLED.value),
        ).fetchone()
        return self._to_entity(row) if row else None

    def daily_counts(self, activity_id: int) -> list[tuple[str, int]]:
        """按日期统计某活动的新增报名数。"""
        rows = self._conn.execute(
            """SELECT substr(r.created_at, 1, 10) AS day, COUNT(*) AS n
               FROM registrations r
               JOIN sessions s ON s.session_id = r.session_id
               WHERE s.activity_id = ?
               GROUP BY day ORDER BY day""",
            (activity_id,),
        ).fetchall()
        return [(row["day"], int(row["n"])) for row in rows]

    def list_by_user(self, user_id: int) -> list[Registration]:
        rows = self._conn.execute(
            "SELECT * FROM registrations WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def list_by_session(self, session_id: int) -> list[Registration]:
        rows = self._conn.execute(
            "SELECT * FROM registrations WHERE session_id = ? ORDER BY created_at",
            (session_id,),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def list_confirmed(self, session_id: int) -> list[Registration]:
        """场次内已确认（未核销）的报名，用于批量标记缺席。"""
        rows = self._conn.execute(
            "SELECT * FROM registrations WHERE session_id = ? AND status = ?",
            (session_id, RegistrationStatus.CONFIRMED.value),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def count_by_status(self, session_id: int, status: RegistrationStatus) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM registrations WHERE session_id = ? AND status = ?",
            (session_id, status.value),
        ).fetchone()
        return int(row["n"])

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> Registration:
        return Registration(
            user_id=row["user_id"],
            session_id=row["session_id"],
            ticket_type_id=row["ticket_type_id"],
            request_no=row["request_no"],
            status=RegistrationStatus(row["status"]),
            created_at=to_datetime(row["created_at"]),
            checked_in_at=to_datetime(row["checked_in_at"]),
            checked_in_by=row["checked_in_by"],
            cancelled_at=to_datetime(row["cancelled_at"]),
            reg_id=row["reg_id"],
        )


class WaitlistRepository:
    """候补表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, entry: WaitlistEntry) -> int:
        cursor = self._conn.execute(
            """INSERT INTO waitlist_entries
               (user_id, session_id, ticket_type_id, queue_no, status,
                notified_at, confirm_deadline, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry.user_id,
                entry.session_id,
                entry.ticket_type_id,
                entry.queue_no,
                entry.status.value,
                to_text(entry.notified_at),
                to_text(entry.confirm_deadline),
                to_text(entry.created_at),
            ),
        )
        entry.wait_id = int(cursor.lastrowid)
        return entry.wait_id

    def update(self, entry: WaitlistEntry) -> None:
        self._conn.execute(
            """UPDATE waitlist_entries
               SET status = ?, notified_at = ?, confirm_deadline = ?
               WHERE wait_id = ?""",
            (
                entry.status.value,
                to_text(entry.notified_at),
                to_text(entry.confirm_deadline),
                entry.wait_id,
            ),
        )

    def get(self, wait_id: int) -> WaitlistEntry | None:
        row = self._conn.execute(
            "SELECT * FROM waitlist_entries WHERE wait_id = ?", (wait_id,)
        ).fetchone()
        return self._to_entity(row) if row else None

    def find_waiting(self, user_id: int, session_id: int) -> WaitlistEntry | None:
        row = self._conn.execute(
            """SELECT * FROM waitlist_entries
               WHERE user_id = ? AND session_id = ? AND status = ?""",
            (user_id, session_id, WaitlistStatus.WAITING.value),
        ).fetchone()
        return self._to_entity(row) if row else None

    def next_queue_no(self, session_id: int) -> int:
        """队尾序号。"""
        row = self._conn.execute(
            "SELECT COALESCE(MAX(queue_no), 0) AS n FROM waitlist_entries WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        return int(row["n"]) + 1

    def head_waiting(
        self, session_id: int, ticket_type_id: int | None = None
    ) -> WaitlistEntry | None:
        """队首仍在等待的候补者；给出票种时只看该票种。"""
        sql = """SELECT * FROM waitlist_entries
                 WHERE session_id = ? AND status = ?"""
        params: list[object] = [session_id, WaitlistStatus.WAITING.value]
        if ticket_type_id is not None:
            sql += " AND ticket_type_id = ?"
            params.append(ticket_type_id)
        sql += " ORDER BY queue_no LIMIT 1"
        row = self._conn.execute(sql, params).fetchone()
        return self._to_entity(row) if row else None

    def list_overdue(self, now: str) -> list[WaitlistEntry]:
        """已过确认截止时间但仍处于等待状态的候补。"""
        rows = self._conn.execute(
            """SELECT * FROM waitlist_entries
               WHERE status = ? AND confirm_deadline IS NOT NULL AND confirm_deadline <= ?""",
            (WaitlistStatus.WAITING.value, now),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def count_by_status(self, session_id: int, status: WaitlistStatus) -> int:
        row = self._conn.execute(
            """SELECT COUNT(*) AS n FROM waitlist_entries
               WHERE session_id = ? AND status = ?""",
            (session_id, status.value),
        ).fetchone()
        return int(row["n"])

    def list_by_user(self, user_id: int) -> list[WaitlistEntry]:
        rows = self._conn.execute(
            "SELECT * FROM waitlist_entries WHERE user_id = ? ORDER BY wait_id DESC",
            (user_id,),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def list_waiting(self, session_id: int) -> list[WaitlistEntry]:
        rows = self._conn.execute(
            """SELECT * FROM waitlist_entries
               WHERE session_id = ? AND status = ? ORDER BY queue_no""",
            (session_id, WaitlistStatus.WAITING.value),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def count_waiting(self, session_id: int) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM waitlist_entries WHERE session_id = ? AND status = ?",
            (session_id, WaitlistStatus.WAITING.value),
        ).fetchone()
        return int(row["n"])

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> WaitlistEntry:
        return WaitlistEntry(
            user_id=row["user_id"],
            session_id=row["session_id"],
            ticket_type_id=row["ticket_type_id"],
            queue_no=row["queue_no"],
            status=WaitlistStatus(row["status"]),
            created_at=to_datetime(row["created_at"]),
            notified_at=to_datetime(row["notified_at"]),
            confirm_deadline=to_datetime(row["confirm_deadline"]),
            wait_id=row["wait_id"],
        )
