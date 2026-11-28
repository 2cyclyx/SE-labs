"""场次与票种仓储。"""

from __future__ import annotations

import sqlite3

from ticketing.domain.enums import SessionStatus, TicketStatus
from ticketing.domain.session import Session, TicketType
from ticketing.infrastructure.repositories.mapping import to_datetime, to_text


class SessionRepository:
    """场次表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, session: Session) -> int:
        cursor = self._conn.execute(
            """INSERT INTO sessions
               (activity_id, start_time, end_time, venue, capacity,
                reg_start_time, reg_deadline, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                session.activity_id,
                to_text(session.start_time),
                to_text(session.end_time),
                session.venue,
                session.capacity,
                to_text(session.reg_start_time),
                to_text(session.reg_deadline),
                session.status.value,
            ),
        )
        session.session_id = int(cursor.lastrowid)
        return session.session_id

    def update(self, session: Session) -> None:
        self._conn.execute(
            """UPDATE sessions
               SET start_time = ?, end_time = ?, venue = ?, capacity = ?,
                   reg_start_time = ?, reg_deadline = ?, status = ?
               WHERE session_id = ?""",
            (
                to_text(session.start_time),
                to_text(session.end_time),
                session.venue,
                session.capacity,
                to_text(session.reg_start_time),
                to_text(session.reg_deadline),
                session.status.value,
                session.session_id,
            ),
        )

    def get(self, session_id: int) -> Session | None:
        row = self._conn.execute(
            "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
        return self._to_entity(row) if row else None

    def list_by_activity(self, activity_id: int) -> list[Session]:
        rows = self._conn.execute(
            "SELECT * FROM sessions WHERE activity_id = ? ORDER BY start_time", (activity_id,)
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def list_unfinished(self) -> list[Session]:
        """未结束且未取消的场次，供定时任务刷新状态。"""
        rows = self._conn.execute(
            """SELECT * FROM sessions
               WHERE status NOT IN (?, ?) ORDER BY start_time""",
            (SessionStatus.FINISHED.value, SessionStatus.CANCELLED.value),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> Session:
        return Session(
            activity_id=row["activity_id"],
            start_time=to_datetime(row["start_time"]),
            end_time=to_datetime(row["end_time"]),
            venue=row["venue"],
            capacity=row["capacity"],
            reg_start_time=to_datetime(row["reg_start_time"]),
            reg_deadline=to_datetime(row["reg_deadline"]),
            status=SessionStatus(row["status"]),
            session_id=row["session_id"],
        )


class TicketTypeRepository:
    """票种表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, ticket: TicketType) -> int:
        cursor = self._conn.execute(
            """INSERT INTO ticket_types
               (session_id, name, price_cents, quota, required_fields, status)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                ticket.session_id,
                ticket.name,
                ticket.price_cents,
                ticket.quota,
                ticket.required_fields,
                ticket.status.value,
            ),
        )
        ticket.ticket_type_id = int(cursor.lastrowid)
        return ticket.ticket_type_id

    def update(self, ticket: TicketType) -> None:
        self._conn.execute(
            """UPDATE ticket_types
               SET name = ?, price_cents = ?, quota = ?, required_fields = ?, status = ?
               WHERE ticket_type_id = ?""",
            (
                ticket.name,
                ticket.price_cents,
                ticket.quota,
                ticket.required_fields,
                ticket.status.value,
                ticket.ticket_type_id,
            ),
        )

    def get(self, ticket_type_id: int) -> TicketType | None:
        row = self._conn.execute(
            "SELECT * FROM ticket_types WHERE ticket_type_id = ?", (ticket_type_id,)
        ).fetchone()
        return self._to_entity(row) if row else None

    def list_by_session(self, session_id: int) -> list[TicketType]:
        rows = self._conn.execute(
            "SELECT * FROM ticket_types WHERE session_id = ? ORDER BY ticket_type_id",
            (session_id,),
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def quota_sum(self, session_id: int) -> int:
        """某场次各票种名额之和，用于校验不超过场次容量。"""
        row = self._conn.execute(
            "SELECT COALESCE(SUM(quota), 0) AS total FROM ticket_types WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        return int(row["total"])

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> TicketType:
        return TicketType(
            session_id=row["session_id"],
            name=row["name"],
            quota=row["quota"],
            price_cents=row["price_cents"],
            required_fields=row["required_fields"],
            status=TicketStatus(row["status"]),
            ticket_type_id=row["ticket_type_id"],
        )
