"""通知服务。

本期只落地站内消息；邮件通道预留了记录，但不连接真实 SMTP，
发送结果直接标记为成功，报告中会说明这一取舍。
"""

from __future__ import annotations

from ticketing.clock import Clock
from ticketing.domain.enums import NotificationChannel, NotificationType
from ticketing.domain.support import Notification
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import NotificationRepository


class NotificationService:
    """生成并记录通知。"""

    def __init__(
        self,
        database: Database,
        notifications: NotificationRepository,
        clock: Clock,
    ) -> None:
        self._database = database
        self._notifications = notifications
        self._clock = clock

    def notify(
        self,
        user_id: int,
        notify_type: NotificationType,
        target_id: int | None = None,
    ) -> None:
        """向站内信箱与邮件各写入一条通知。"""
        now = self._clock.now()
        with self._database.transaction():
            for channel in (NotificationChannel.INBOX, NotificationChannel.EMAIL):
                notice = Notification(
                    user_id=user_id,
                    type=notify_type,
                    channel=channel,
                    target_id=target_id,
                    created_at=now,
                )
                self._notifications.add(notice)
                notice.mark_sent(now)
                self._notifications.update(notice)

    def list_for_user(self, user_id: int) -> list[Notification]:
        """某用户的全部通知，按时间倒序。"""
        return self._notifications.list_by_user(user_id)
