"""领域枚举。

全部使用 ``StrEnum``，便于直接持久化为文本，也避免各处出现魔法字符串。
"""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    """用户角色。"""

    PARTICIPANT = "PARTICIPANT"
    ORGANIZER = "ORGANIZER"
    VERIFIER = "VERIFIER"
    ADMIN = "ADMIN"


class ActivityStatus(StrEnum):
    """活动状态。"""

    DRAFT = "DRAFT"
    PENDING = "PENDING"
    PUBLISHED = "PUBLISHED"
    FINISHED = "FINISHED"
    CANCELLED = "CANCELLED"


class SessionStatus(StrEnum):
    """场次状态。"""

    NOT_STARTED = "NOT_STARTED"
    REGISTERING = "REGISTERING"
    REG_CLOSED = "REG_CLOSED"
    ONGOING = "ONGOING"
    FINISHED = "FINISHED"
    CANCELLED = "CANCELLED"


class TicketStatus(StrEnum):
    """票种状态。"""

    NOT_ON_SALE = "NOT_ON_SALE"
    ON_SALE = "ON_SALE"
    SOLD_OUT = "SOLD_OUT"
    SUSPENDED = "SUSPENDED"


class RegistrationStatus(StrEnum):
    """报名记录状态。

    候补不在本枚举内：候补由 ``WaitlistEntry`` 单独表达，
    一条报名记录只表示"确实占用了一个名额"。
    """

    CONFIRMED = "CONFIRMED"
    CHECKED_IN = "CHECKED_IN"
    CANCELLED = "CANCELLED"
    ABSENT = "ABSENT"
    EXPIRED = "EXPIRED"


class WaitlistStatus(StrEnum):
    """候补记录状态。"""

    WAITING = "WAITING"
    PROMOTED = "PROMOTED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class VerifierStatus(StrEnum):
    """检票授权状态。"""

    INVITED = "INVITED"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"


class NotificationType(StrEnum):
    """通知类型。"""

    REGISTER_SUCCESS = "REGISTER_SUCCESS"
    WAITLIST_PROMOTED = "WAITLIST_PROMOTED"
    ACTIVITY_CHANGED = "ACTIVITY_CHANGED"
    ACTIVITY_CANCELLED = "ACTIVITY_CANCELLED"


class NotificationChannel(StrEnum):
    """通知渠道。"""

    INBOX = "INBOX"
    EMAIL = "EMAIL"


class NotificationStatus(StrEnum):
    """通知发送状态。"""

    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"
