"""活动仓储。"""

from __future__ import annotations

import sqlite3

from ticketing.domain.activity import Activity
from ticketing.domain.enums import ActivityStatus
from ticketing.infrastructure.repositories.mapping import to_datetime, to_text


class ActivityRepository:
    """活动表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, activity: Activity) -> int:
        cursor = self._conn.execute(
            """INSERT INTO activities
               (org_id, title, description, cover, status, reject_reason,
                owner_id, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                activity.org_id,
                activity.title,
                activity.description,
                activity.cover,
                activity.status.value,
                activity.reject_reason,
                activity.owner_id,
                to_text(activity.created_at),
                to_text(activity.updated_at),
            ),
        )
        activity.activity_id = int(cursor.lastrowid)
        return activity.activity_id

    def update(self, activity: Activity) -> None:
        self._conn.execute(
            """UPDATE activities
               SET title = ?, description = ?, cover = ?, status = ?,
                   reject_reason = ?, updated_at = ?
               WHERE activity_id = ?""",
            (
                activity.title,
                activity.description,
                activity.cover,
                activity.status.value,
                activity.reject_reason,
                to_text(activity.updated_at),
                activity.activity_id,
            ),
        )

    def get(self, activity_id: int) -> Activity | None:
        row = self._conn.execute(
            "SELECT * FROM activities WHERE activity_id = ?", (activity_id,)
        ).fetchone()
        return self._to_entity(row) if row else None

    def list_by_org(self, org_id: int) -> list[Activity]:
        rows = self._conn.execute(
            "SELECT * FROM activities WHERE org_id = ? ORDER BY updated_at DESC", (org_id,)
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def list_by_status(self, status: ActivityStatus) -> list[Activity]:
        rows = self._conn.execute(
            "SELECT * FROM activities WHERE status = ? ORDER BY updated_at DESC", (status.value,)
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    def list_published(self) -> list[Activity]:
        return self.list_by_status(ActivityStatus.PUBLISHED)

    def list_all(self) -> list[Activity]:
        rows = self._conn.execute("SELECT * FROM activities ORDER BY updated_at DESC").fetchall()
        return [self._to_entity(row) for row in rows]

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> Activity:
        return Activity(
            org_id=row["org_id"],
            title=row["title"],
            owner_id=row["owner_id"],
            description=row["description"],
            cover=row["cover"],
            status=ActivityStatus(row["status"]),
            reject_reason=row["reject_reason"],
            activity_id=row["activity_id"],
            created_at=to_datetime(row["created_at"]),
            updated_at=to_datetime(row["updated_at"]),
        )
