"""用户与机构仓储。"""

from __future__ import annotations

import sqlite3

from ticketing.domain.enums import Role
from ticketing.domain.user import Organization, User
from ticketing.infrastructure.repositories.mapping import to_datetime, to_text


class OrganizationRepository:
    """机构表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, org: Organization) -> int:
        cursor = self._conn.execute(
            "INSERT INTO organizations (name, qualification, status) VALUES (?, ?, ?)",
            (org.name, org.qualification, org.status),
        )
        org.org_id = int(cursor.lastrowid)
        return org.org_id

    def get(self, org_id: int) -> Organization | None:
        row = self._conn.execute(
            "SELECT * FROM organizations WHERE org_id = ?", (org_id,)
        ).fetchone()
        return self._to_entity(row) if row else None

    def list_all(self) -> list[Organization]:
        rows = self._conn.execute("SELECT * FROM organizations ORDER BY org_id").fetchall()
        return [self._to_entity(row) for row in rows]

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> Organization:
        return Organization(
            name=row["name"],
            qualification=row["qualification"],
            status=row["status"],
            org_id=row["org_id"],
        )


class UserRepository:
    """用户表访问。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, user: User) -> int:
        cursor = self._conn.execute(
            """INSERT INTO users
               (phone, password_hash, name, role, org_id, status, fail_count, locked_until)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user.phone,
                user.password_hash,
                user.name,
                user.role.value,
                user.org_id,
                user.status,
                user.fail_count,
                to_text(user.locked_until),
            ),
        )
        user.user_id = int(cursor.lastrowid)
        return user.user_id

    def update(self, user: User) -> None:
        self._conn.execute(
            """UPDATE users
               SET phone = ?, password_hash = ?, name = ?, role = ?, org_id = ?,
                   status = ?, fail_count = ?, locked_until = ?
               WHERE user_id = ?""",
            (
                user.phone,
                user.password_hash,
                user.name,
                user.role.value,
                user.org_id,
                user.status,
                user.fail_count,
                to_text(user.locked_until),
                user.user_id,
            ),
        )

    def get(self, user_id: int) -> User | None:
        row = self._conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return self._to_entity(row) if row else None

    def get_by_phone(self, phone: str) -> User | None:
        row = self._conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        return self._to_entity(row) if row else None

    def list_by_role(self, role: Role) -> list[User]:
        rows = self._conn.execute(
            "SELECT * FROM users WHERE role = ? ORDER BY user_id", (role.value,)
        ).fetchall()
        return [self._to_entity(row) for row in rows]

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> User:
        return User(
            phone=row["phone"],
            password_hash=row["password_hash"],
            name=row["name"],
            role=Role(row["role"]),
            org_id=row["org_id"],
            status=row["status"],
            fail_count=row["fail_count"],
            locked_until=to_datetime(row["locked_until"]),
            user_id=row["user_id"],
        )
