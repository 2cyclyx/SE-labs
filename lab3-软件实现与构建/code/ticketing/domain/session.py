"""场次与票种。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ticketing.domain.enums import SessionStatus, TicketStatus
from ticketing.domain.errors import QuotaExceeded, RuleViolation


@dataclass
class Session:
    """活动的具体场次，容量与报名时间按场次独立设置。"""

    activity_id: int
    start_time: datetime
    end_time: datetime
    venue: str
    capacity: int
    reg_start_time: datetime
    reg_deadline: datetime
    status: SessionStatus = SessionStatus.NOT_STARTED
    session_id: int | None = None

    def status_at(self, now: datetime) -> SessionStatus:
        """按时间推导此刻应有的状态。

        直接由时间计算，而不是逐级推进，避免服务停跑一段时间后状态卡在中间。
        """
        if now >= self.end_time:
            return SessionStatus.FINISHED
        if now >= self.start_time:
            return SessionStatus.ONGOING
        if now >= self.reg_deadline:
            return SessionStatus.REG_CLOSED
        if now >= self.reg_start_time:
            return SessionStatus.REGISTERING
        return SessionStatus.NOT_STARTED

    def refresh_status(self, now: datetime) -> bool:
        """把状态同步到当前时间，返回是否发生变化。"""
        if self.status is SessionStatus.CANCELLED:
            return False
        latest = self.status_at(now)
        if latest is self.status:
            return False
        self.status = latest
        return True

    def is_registerable(self, now: datetime) -> bool:
        """是否处于可报名时间窗口内。"""
        if self.status is SessionStatus.CANCELLED:
            return False
        return self.reg_start_time <= now < self.reg_deadline

    def cancel(self) -> None:
        """随活动取消而取消。"""
        self.status = SessionStatus.CANCELLED


@dataclass
class TicketType:
    """场次下的票种，名额独立。"""

    session_id: int
    name: str
    quota: int
    price_cents: int = 0
    required_fields: str = ""
    status: TicketStatus = TicketStatus.ON_SALE
    ticket_type_id: int | None = None

    def remaining(self, sold: int) -> int:
        """剩余名额，不会出现负数。"""
        return max(self.quota - sold, 0)

    def ensure_sellable(self, remaining: int) -> None:
        """报名前校验票种可售且仍有名额。"""
        if self.status is not TicketStatus.ON_SALE:
            raise RuleViolation(f"票种「{self.name}」当前不可售")
        if remaining <= 0:
            raise QuotaExceeded()
