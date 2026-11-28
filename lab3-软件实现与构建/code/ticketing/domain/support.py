"""检票授权、通知与操作日志。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ticketing.domain.enums import (
    NotificationChannel,
    NotificationStatus,
    NotificationType,
    VerifierStatus,
)
from ticketing.domain.errors import InvalidTransition


@dataclass
class SessionVerifier:
    """检票人员对某一场次的临时授权。"""

    user_id: int
    session_id: int
    invite_token: str
    expire_at: datetime
    status: VerifierStatus = VerifierStatus.INVITED
    verifier_id: int | None = None

    def accept(self) -> None:
        """检票人员接受邀请并自行设置密码后生效。"""
        if self.status is not VerifierStatus.INVITED:
            raise InvalidTransition("检票授权", self.status, "接受邀请")
        self.status = VerifierStatus.ACTIVE

    def expire(self) -> None:
        """活动结束后授权失效。"""
        if self.status is VerifierStatus.EXPIRED:
            return
        self.status = VerifierStatus.EXPIRED

    def is_valid(self, now: datetime) -> bool:
        """此刻是否可用。"""
        return self.status is VerifierStatus.ACTIVE and now < self.expire_at


@dataclass
class Notification:
    """站内消息或邮件通知。"""

    user_id: int
    type: NotificationType
    channel: NotificationChannel = NotificationChannel.INBOX
    target_id: int | None = None
    status: NotificationStatus = NotificationStatus.PENDING
    sent_at: datetime | None = None
    created_at: datetime | None = None
    notify_id: int | None = None

    def mark_sent(self, now: datetime) -> None:
        """记录送达时间。"""
        self.status = NotificationStatus.SENT
        self.sent_at = now

    def mark_failed(self) -> None:
        """邮件通道失败时保留站内消息，仅标记该条失败。"""
        self.status = NotificationStatus.FAILED


@dataclass
class OperationLog:
    """关键操作留痕，只增不删。"""

    action: str
    target_type: str
    operator_id: int | None = None
    target_id: int | None = None
    result: str = "SUCCESS"
    created_at: datetime | None = None
    log_id: int | None = None
