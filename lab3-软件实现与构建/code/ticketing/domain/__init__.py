"""领域层：实体、状态枚举与业务规则。"""

from ticketing.domain.activity import Activity
from ticketing.domain.enums import (
    ActivityStatus,
    NotificationChannel,
    NotificationStatus,
    NotificationType,
    RegistrationStatus,
    Role,
    SessionStatus,
    TicketStatus,
    VerifierStatus,
    WaitlistStatus,
)
from ticketing.domain.errors import (
    AccountLocked,
    AlreadyCheckedIn,
    AuthenticationError,
    DomainError,
    DuplicateRegistration,
    InvalidTransition,
    QuotaExceeded,
    RegistrationClosed,
    RuleViolation,
)
from ticketing.domain.registration import Registration, WaitlistEntry
from ticketing.domain.session import Session, TicketType
from ticketing.domain.support import Notification, OperationLog, SessionVerifier
from ticketing.domain.user import Organization, User

__all__ = [
    "AccountLocked",
    "Activity",
    "ActivityStatus",
    "AlreadyCheckedIn",
    "AuthenticationError",
    "DomainError",
    "DuplicateRegistration",
    "InvalidTransition",
    "Notification",
    "NotificationChannel",
    "NotificationStatus",
    "NotificationType",
    "OperationLog",
    "Organization",
    "QuotaExceeded",
    "Registration",
    "RegistrationClosed",
    "RegistrationStatus",
    "Role",
    "RuleViolation",
    "Session",
    "SessionStatus",
    "SessionVerifier",
    "TicketStatus",
    "TicketType",
    "User",
    "VerifierStatus",
    "WaitlistEntry",
    "WaitlistStatus",
]
