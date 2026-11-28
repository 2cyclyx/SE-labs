"""报名记录与候补记录。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ticketing.domain.enums import RegistrationStatus, WaitlistStatus
from ticketing.domain.errors import AlreadyCheckedIn, InvalidTransition

ACTIVE_REGISTRATION_STATUSES = frozenset(
    {RegistrationStatus.CONFIRMED, RegistrationStatus.CHECKED_IN}
)


@dataclass
class Registration:
    """一条报名记录，表示确实占用了一个名额。"""

    user_id: int
    session_id: int
    ticket_type_id: int
    request_no: str
    status: RegistrationStatus = RegistrationStatus.CONFIRMED
    created_at: datetime | None = None
    checked_in_at: datetime | None = None
    checked_in_by: int | None = None
    cancelled_at: datetime | None = None
    reg_id: int | None = None

    @property
    def is_active(self) -> bool:
        """是否仍占用名额。"""
        return self.status in ACTIVE_REGISTRATION_STATUSES

    def cancel(self, now: datetime) -> None:
        """用户取消报名，名额释放，并记录取消时间用于冷却判断。"""
        self._require(RegistrationStatus.CONFIRMED, "取消报名")
        self.status = RegistrationStatus.CANCELLED
        self.cancelled_at = now

    def check_in(self, operator_id: int, now: datetime) -> None:
        """现场核销。重复扫码抛出专门异常，交由界面提示首次核销时间。"""
        if self.status is RegistrationStatus.CHECKED_IN:
            raise AlreadyCheckedIn(self.checked_in_at)
        self._require(RegistrationStatus.CONFIRMED, "核销")
        self.status = RegistrationStatus.CHECKED_IN
        self.checked_in_at = now
        self.checked_in_by = operator_id

    def mark_absent(self) -> None:
        """场次结束仍未核销。"""
        self._require(RegistrationStatus.CONFIRMED, "标记缺席")
        self.status = RegistrationStatus.ABSENT

    def invalidate(self) -> None:
        """活动取消导致的失效。"""
        self._require(RegistrationStatus.CONFIRMED, "置为失效")
        self.status = RegistrationStatus.EXPIRED

    def _require(self, expected: RegistrationStatus, action: str) -> None:
        if self.status is not expected:
            raise InvalidTransition("报名记录", self.status, action)


@dataclass
class WaitlistEntry:
    """候补队列中的一条记录。"""

    user_id: int
    session_id: int
    ticket_type_id: int
    queue_no: int
    status: WaitlistStatus = WaitlistStatus.WAITING
    created_at: datetime | None = None
    notified_at: datetime | None = None
    confirm_deadline: datetime | None = None
    wait_id: int | None = None

    def notify(self, now: datetime, deadline: datetime) -> None:
        """名额释放后通知候补者，并记录确认截止时间。"""
        self._require("通知候补")
        self.notified_at = now
        self.confirm_deadline = deadline

    def promote(self) -> None:
        """候补者确认，转为正式报名。"""
        self._require("转为正式报名")
        self.status = WaitlistStatus.PROMOTED

    def expire(self) -> None:
        """超时未确认或活动取消。"""
        self._require("置为失效")
        self.status = WaitlistStatus.EXPIRED

    def cancel(self) -> None:
        """用户主动放弃候补。"""
        self._require("取消候补")
        self.status = WaitlistStatus.CANCELLED

    def is_confirmation_expired(self, now: datetime) -> bool:
        """是否已超过确认时限。"""
        return (
            self.status is WaitlistStatus.WAITING
            and self.confirm_deadline is not None
            and now >= self.confirm_deadline
        )

    def _require(self, action: str) -> None:
        if self.status is not WaitlistStatus.WAITING:
            raise InvalidTransition("候补记录", self.status, action)
