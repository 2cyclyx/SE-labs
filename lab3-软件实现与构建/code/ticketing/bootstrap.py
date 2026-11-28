"""组合根：装配数据库、仓储、服务与默认管理员。"""

from __future__ import annotations

import os
from pathlib import Path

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
from ticketing.clock import Clock, SystemClock
from ticketing.context import AppContext
from ticketing.domain.enums import Role
from ticketing.domain.user import User
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.db import connect, initialize
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    LogRepository,
    NotificationRepository,
    OrganizationRepository,
    RegistrationRepository,
    SessionRepository,
    TicketTypeRepository,
    UserRepository,
    VerifierRepository,
    WaitlistRepository,
)
from ticketing.security import hash_password

DEFAULT_ADMIN_PHONE = "13900000000"
DEFAULT_ADMIN_PASSWORD = "admin123"


def default_db_path() -> Path:
    """数据库位置：Windows 放 LOCALAPPDATA，其他系统放用户目录。"""
    base = os.getenv("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "MaotuanTicketing" / "ticketing.db"


def build_context(  # pylint: disable=too-many-locals
    db_path: Path | str | None = None, clock: Clock | None = None
) -> AppContext:
    """创建连接、仓储与服务，并在首次运行时写入默认管理员。"""
    path = Path(db_path) if db_path is not None else default_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = connect(path)
    initialize(connection)

    database = Database(connection)
    clock = clock or SystemClock()

    users = UserRepository(connection)
    organizations = OrganizationRepository(connection)
    activities = ActivityRepository(connection)
    sessions = SessionRepository(connection)
    tickets = TicketTypeRepository(connection)
    registrations = RegistrationRepository(connection)
    waitlists = WaitlistRepository(connection)
    verifiers = VerifierRepository(connection)
    notifications = NotificationRepository(connection)
    logs = LogRepository(connection)

    audit = AuditService(database=database, logs=logs, clock=clock)
    notifications_service = NotificationService(
        database=database, notifications=notifications, clock=clock
    )
    auth = AuthService(
        database=database, users=users, organizations=organizations, clock=clock
    )
    activity_service = ActivityService(
        database=database,
        activities=activities,
        sessions=sessions,
        tickets=tickets,
        registrations=registrations,
        waitlists=waitlists,
        notifications=notifications_service,
        audit=audit,
        clock=clock,
    )
    waitlist_service = WaitlistService(
        database=database,
        waitlists=waitlists,
        registrations=registrations,
        sessions=sessions,
        tickets=tickets,
        activities=activities,
        notifications=notifications_service,
        audit=audit,
        clock=clock,
    )
    registration_service = RegistrationService(
        database=database,
        registrations=registrations,
        sessions=sessions,
        tickets=tickets,
        activities=activities,
        waitlists=waitlist_service,
        notifications=notifications_service,
        audit=audit,
        clock=clock,
    )
    checkin_service = CheckInService(
        database=database,
        registrations=registrations,
        activities=activities,
        sessions=sessions,
        tickets=tickets,
        users=users,
        verifiers=verifiers,
        audit=audit,
        clock=clock,
    )
    statistics_service = StatisticsService(
        activities=activities,
        sessions=sessions,
        registrations=registrations,
        waitlists=waitlists,
    )
    export_service = ExportService(
        registrations=registrations,
        sessions=sessions,
        tickets=tickets,
        users=users,
        activities=activities,
    )
    scheduler_service = SchedulerService(
        database=database,
        activities=activities,
        sessions=sessions,
        registrations=registrations,
        waitlists=waitlist_service,
        clock=clock,
    )
    verifier_service = VerifierService(
        database=database,
        users=users,
        verifiers=verifiers,
        sessions=sessions,
        activities=activities,
        clock=clock,
    )

    _ensure_default_admin(users)

    return AppContext(
        clock=clock,
        auth=auth,
        activities=activity_service,
        registrations=registration_service,
        waitlists=waitlist_service,
        checkin=checkin_service,
        statistics=statistics_service,
        export=export_service,
        notifications=notifications_service,
        audit=audit,
        scheduler=scheduler_service,
        verifiers=verifier_service,
    )


def _ensure_default_admin(users: UserRepository) -> None:
    if users.list_by_role(Role.ADMIN):
        return
    users.add(
        User(
            phone=DEFAULT_ADMIN_PHONE,
            password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
            name="系统管理员",
            role=Role.ADMIN,
        )
    )
