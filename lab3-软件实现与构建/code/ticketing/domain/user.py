"""用户与机构。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from ticketing.domain.enums import Role

MAX_LOGIN_FAILURES = 5
LOCK_DURATION = timedelta(minutes=15)


@dataclass
class Organization:
    """活动主办机构。组织者账号必须归属机构。"""

    name: str
    qualification: str = ""
    status: str = "ACTIVE"
    org_id: int | None = None


@dataclass
class User:
    """系统用户，四类角色共用一张表。"""

    phone: str
    password_hash: str
    name: str
    role: Role
    org_id: int | None = None
    status: str = "ACTIVE"
    fail_count: int = 0
    locked_until: datetime | None = None
    user_id: int | None = None

    def is_locked(self, now: datetime) -> bool:
        """账号是否处于锁定期。"""
        return self.locked_until is not None and now < self.locked_until

    def record_login_failure(self, now: datetime) -> None:
        """累计一次登录失败，达到阈值后锁定一段时间。"""
        self.fail_count += 1
        if self.fail_count >= MAX_LOGIN_FAILURES:
            self.locked_until = now + LOCK_DURATION

    def reset_login_failures(self) -> None:
        """登录成功后清零失败计数并解除锁定。"""
        self.fail_count = 0
        self.locked_until = None

    def is_organizer(self) -> bool:
        """是否为组织者。"""
        return self.role is Role.ORGANIZER
