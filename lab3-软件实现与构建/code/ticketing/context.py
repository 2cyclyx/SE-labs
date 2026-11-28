"""应用上下文：界面层通过它访问全部服务。"""

from __future__ import annotations

from dataclasses import dataclass

from ticketing.application import (
    ActivityService,
    AuditService,
    AuthService,
    CheckInService,
    ExportService,
    NotificationService,
    RegistrationService,
    SchedulerService,
    StatisticsService,
    WaitlistService,
)
from ticketing.application.verifier_service import VerifierService
from ticketing.clock import Clock


@dataclass
class AppContext:  # pylint: disable=too-many-instance-attributes
    """一次运行所需的依赖集合。"""

    clock: Clock
    auth: AuthService
    activities: ActivityService
    registrations: RegistrationService
    waitlists: WaitlistService
    checkin: CheckInService
    statistics: StatisticsService
    export: ExportService
    notifications: NotificationService
    audit: AuditService
    scheduler: SchedulerService
    verifiers: VerifierService
