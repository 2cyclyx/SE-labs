"""应用服务的集成测试：真实 SQLite + 冻结时钟。"""

# pylint: disable=redefined-outer-name

from __future__ import annotations

import csv
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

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
from ticketing.application.checkin_service import make_checkin_code
from ticketing.application.dto import SessionSpec, TicketSpec
from ticketing.clock import FrozenClock
from ticketing.domain.enums import (
    ActivityStatus,
    RegistrationStatus,
    Role,
    SessionStatus,
)
from ticketing.domain.errors import (
    AccountLocked,
    DuplicateRegistration,
    QuotaExceeded,
    RegistrationClosed,
    RuleViolation,
)
from ticketing.domain.support import SessionVerifier
from ticketing.domain.user import User
from ticketing.infrastructure.database import Database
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

NOW = datetime(2026, 11, 1, 9, 0)
SESSION_START = datetime(2026, 11, 15, 14, 0)
SESSION_END = datetime(2026, 11, 15, 16, 0)
REG_OPEN = datetime(2026, 11, 1, 8, 0)
REG_CLOSE = datetime(2026, 11, 15, 12, 0)


@pytest.fixture
def world(conn):  # pylint: disable=too-many-locals
    """装配全部服务，并准备管理员、组织者与参与者。"""
    database = Database(conn)
    clock = FrozenClock(NOW)

    users = UserRepository(conn)
    organizations = OrganizationRepository(conn)
    activities_repo = ActivityRepository(conn)
    sessions_repo = SessionRepository(conn)
    tickets_repo = TicketTypeRepository(conn)
    registrations_repo = RegistrationRepository(conn)
    waitlists_repo = WaitlistRepository(conn)
    verifiers_repo = VerifierRepository(conn)
    notifications_repo = NotificationRepository(conn)
    logs_repo = LogRepository(conn)

    audit = AuditService(database=database, logs=logs_repo, clock=clock)
    notifications = NotificationService(
        database=database, notifications=notifications_repo, clock=clock
    )
    auth = AuthService(
        database=database, users=users, organizations=organizations, clock=clock
    )
    activity_service = ActivityService(
        database=database,
        activities=activities_repo,
        sessions=sessions_repo,
        tickets=tickets_repo,
        registrations=registrations_repo,
        waitlists=waitlists_repo,
        notifications=notifications,
        audit=audit,
        clock=clock,
    )
    waitlist_service = WaitlistService(
        database=database,
        waitlists=waitlists_repo,
        registrations=registrations_repo,
        sessions=sessions_repo,
        tickets=tickets_repo,
        activities=activities_repo,
        notifications=notifications,
        audit=audit,
        clock=clock,
    )
    registration_service = RegistrationService(
        database=database,
        registrations=registrations_repo,
        sessions=sessions_repo,
        tickets=tickets_repo,
        activities=activities_repo,
        waitlists=waitlist_service,
        notifications=notifications,
        audit=audit,
        clock=clock,
    )
    checkin_service = CheckInService(
        database=database,
        registrations=registrations_repo,
        activities=activities_repo,
        sessions=sessions_repo,
        tickets=tickets_repo,
        users=users,
        verifiers=verifiers_repo,
        audit=audit,
        clock=clock,
    )
    statistics_service = StatisticsService(
        activities=activities_repo,
        sessions=sessions_repo,
        registrations=registrations_repo,
        waitlists=waitlists_repo,
    )
    export_service = ExportService(
        registrations=registrations_repo,
        sessions=sessions_repo,
        tickets=tickets_repo,
        users=users,
        activities=activities_repo,
    )
    scheduler_service = SchedulerService(
        database=database,
        activities=activities_repo,
        sessions=sessions_repo,
        registrations=registrations_repo,
        waitlists=waitlist_service,
        clock=clock,
    )

    admin = User(
        phone="13000000000",
        password_hash=hash_password("admin123"),
        name="平台管理员",
        role=Role.ADMIN,
    )
    users.add(admin)
    organizer = auth.create_organizer(
        admin,
        org_name="星野文化",
        qualification="营业执照",
        phone="13100000000",
        password="org123456",
        name="陈一帆",
    )
    participant = auth.register_participant("13800138000", "pass1234", "刘浩然")

    return SimpleNamespace(
        conn=conn,
        database=database,
        clock=clock,
        users=users,
        activities_repo=activities_repo,
        sessions_repo=sessions_repo,
        tickets_repo=tickets_repo,
        registrations_repo=registrations_repo,
        waitlists_repo=waitlists_repo,
        verifiers_repo=verifiers_repo,
        notifications_repo=notifications_repo,
        audit=audit,
        notifications=notifications,
        auth=auth,
        activities=activity_service,
        waitlists=waitlist_service,
        registrations=registration_service,
        checkin=checkin_service,
        statistics=statistics_service,
        export=export_service,
        scheduler=scheduler_service,
        admin=admin,
        organizer=organizer,
        participant=participant,
    )


def publish_activity(world, quota: int = 2):
    """建一个已发布的活动，返回 (activity, session_id, ticket_type_id)。"""
    activity = world.activities.create_activity(world.organizer, "测试活动", "描述")
    session = world.activities.add_session(
        world.organizer,
        activity.activity_id,
        SessionSpec(
            start_time=SESSION_START,
            end_time=SESSION_END,
            venue="报告厅",
            capacity=quota,
            reg_start_time=REG_OPEN,
            reg_deadline=REG_CLOSE,
        ),
    )
    ticket = world.activities.add_ticket_type(
        world.organizer,
        session.session_id,
        TicketSpec(name="普通票", price_cents=0, quota=quota),
    )
    world.activities.submit_audit(world.organizer, activity.activity_id)
    world.activities.audit(world.admin, activity.activity_id, True)
    return activity, session.session_id, ticket.ticket_type_id


def register(world, user, session_id, ticket_type_id, request_no="req-1"):
    return world.registrations.register(user, session_id, ticket_type_id, request_no)


def add_verifier(world, session_id: int) -> User:
    """创建一个已激活的检票人员。"""
    verifier = User(
        phone="13200000000",
        password_hash=hash_password("check123"),
        name="王敏",
        role=Role.VERIFIER,
    )
    world.users.add(verifier)
    record = SessionVerifier(
        user_id=verifier.user_id,
        session_id=session_id,
        invite_token="token-1",
        expire_at=SESSION_END,
    )
    world.verifiers_repo.add(record)
    record.accept()
    world.verifiers_repo.update(record)
    return verifier


def test_register_success_creates_notification(world):
    _, session_id, ticket_id = publish_activity(world)

    registration = register(world, world.participant, session_id, ticket_id)

    assert registration.status is RegistrationStatus.CONFIRMED
    assert world.registrations.my_registration(world.participant, session_id) is not None
    assert world.notifications.list_for_user(world.participant.user_id)


def test_duplicate_registration_rejected(world):
    _, session_id, ticket_id = publish_activity(world)
    register(world, world.participant, session_id, ticket_id)

    with pytest.raises(DuplicateRegistration):
        register(world, world.participant, session_id, ticket_id, request_no="req-2")


def test_same_request_no_is_idempotent(world):
    _, session_id, ticket_id = publish_activity(world)

    first = register(world, world.participant, session_id, ticket_id)
    second = register(world, world.participant, session_id, ticket_id)

    assert second.reg_id == first.reg_id


def test_sold_out_raises_quota_exceeded(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    register(world, world.participant, session_id, ticket_id)

    other = world.auth.register_participant("13800138001", "pass1234", "李四")
    with pytest.raises(QuotaExceeded):
        register(world, other, session_id, ticket_id, request_no="req-2")


def test_registration_closed_after_deadline(world):
    _, session_id, ticket_id = publish_activity(world)
    world.clock.advance(timedelta(days=15))

    with pytest.raises(RegistrationClosed):
        register(world, world.participant, session_id, ticket_id)


def test_cancel_enforces_24_hour_cooldown(world):
    _, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)

    world.registrations.cancel(world.participant, registration.reg_id)
    with pytest.raises(RuleViolation):
        register(world, world.participant, session_id, ticket_id, request_no="req-2")

    world.clock.advance(timedelta(hours=25))
    again = register(world, world.participant, session_id, ticket_id, request_no="req-3")
    assert again.status is RegistrationStatus.CONFIRMED


def test_cancel_notifies_waitlist_head(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    first = register(world, world.participant, session_id, ticket_id)

    other = world.auth.register_participant("13800138001", "pass1234", "李四")
    entry = world.waitlists.enqueue(other, session_id, ticket_id)

    world.registrations.cancel(world.participant, first.reg_id)

    assert world.waitlists.my_entry(other, session_id) is not None
    loaded = world.waitlists_repo.get(entry.wait_id)
    assert loaded.notified_at is not None
    assert loaded.confirm_deadline == NOW + timedelta(hours=1)


def test_waitlist_confirm_creates_registration(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    first = register(world, world.participant, session_id, ticket_id)

    other = world.auth.register_participant("13800138001", "pass1234", "李四")
    entry = world.waitlists.enqueue(other, session_id, ticket_id)
    world.registrations.cancel(world.participant, first.reg_id)

    registration = world.waitlists.confirm(other, entry.wait_id)

    assert registration.status is RegistrationStatus.CONFIRMED
    assert world.waitlists_repo.get(entry.wait_id).status.value == "PROMOTED"


def test_waitlist_timeout_expires(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    first = register(world, world.participant, session_id, ticket_id)

    other = world.auth.register_participant("13800138001", "pass1234", "李四")
    entry = world.waitlists.enqueue(other, session_id, ticket_id)
    world.registrations.cancel(world.participant, first.reg_id)

    world.clock.advance(timedelta(hours=2))
    world.scheduler.tick()

    assert world.waitlists_repo.get(entry.wait_id).status.value == "EXPIRED"


def test_check_in_and_duplicate(world):
    _, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)
    verifier = add_verifier(world, session_id)
    code = make_checkin_code(registration.reg_id, registration.request_no)

    result = world.checkin.check_in(verifier, session_id, code)
    assert result.duplicate is False
    assert result.user_name == "刘浩然"

    repeat = world.checkin.check_in(verifier, session_id, code)
    assert repeat.duplicate is True
    assert repeat.checked_in_at == result.checked_in_at


def test_check_in_rejects_other_session(world):
    _, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)
    verifier = add_verifier(world, session_id)
    code = make_checkin_code(registration.reg_id, registration.request_no)

    with pytest.raises(RuleViolation):
        world.checkin.check_in(verifier, session_id + 1, code)


def test_check_in_requires_authorization(world):
    _, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)
    code = make_checkin_code(registration.reg_id, registration.request_no)

    stranger = User(
        phone="13300000000",
        password_hash=hash_password("x"),
        name="路人",
        role=Role.VERIFIER,
    )
    world.users.add(stranger)

    with pytest.raises(RuleViolation):
        world.checkin.check_in(stranger, session_id, code)


def test_audit_reject_requires_reason(world):
    activity = world.activities.create_activity(world.organizer, "待审活动")
    session = world.activities.add_session(
        world.organizer,
        activity.activity_id,
        SessionSpec(SESSION_START, SESSION_END, "报告厅", 10, REG_OPEN, REG_CLOSE),
    )
    world.activities.add_ticket_type(
        world.organizer, session.session_id, TicketSpec("普通票", 0, 10)
    )
    world.activities.submit_audit(world.organizer, activity.activity_id)

    with pytest.raises(RuleViolation):
        world.activities.audit(world.admin, activity.activity_id, False, "")

    rejected = world.activities.audit(
        world.admin, activity.activity_id, False, "场地信息不完整"
    )
    assert rejected.status is ActivityStatus.DRAFT
    assert rejected.reject_reason == "场地信息不完整"


def test_cancel_activity_invalidates_registrations(world):
    activity, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)

    world.activities.cancel_activity(world.admin, activity.activity_id)

    loaded = world.registrations_repo.get(registration.reg_id)
    assert loaded.status is RegistrationStatus.EXPIRED
    assert world.sessions_repo.get(session_id).status is SessionStatus.CANCELLED


def test_scheduler_marks_absent_and_finishes_activity(world):
    activity, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)

    world.clock.advance(timedelta(days=20))
    report = world.scheduler.tick()

    assert report.marked_absent == 1
    assert world.registrations_repo.get(registration.reg_id).status is RegistrationStatus.ABSENT
    assert world.activities_repo.get(activity.activity_id).status is ActivityStatus.FINISHED


def test_statistics_summary(world):
    activity, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)
    verifier = add_verifier(world, session_id)
    world.checkin.check_in(
        verifier, session_id, make_checkin_code(registration.reg_id, registration.request_no)
    )

    summary = world.statistics.session_summaries(activity.activity_id)[0]

    assert summary.confirmed == 1
    assert summary.checked_in == 1
    assert summary.check_in_rate == 1.0


def test_export_writes_csv(world, tmp_path):
    _, session_id, ticket_id = publish_activity(world)
    register(world, world.participant, session_id, ticket_id)

    paths = world.export.export_session(session_id, tmp_path)

    assert len(paths) == 1
    with paths[0].open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0][0] == "姓名"
    assert rows[1][0] == "刘浩然"


def test_login_locks_after_failures(world):
    for _ in range(5):
        with pytest.raises(Exception):
            world.auth.login("13800138000", "wrong-password")

    with pytest.raises(AccountLocked):
        world.auth.login("13800138000", "pass1234")
