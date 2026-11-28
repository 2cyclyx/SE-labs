"""仓储层的集成测试（真实 SQLite）。"""

from __future__ import annotations

from datetime import datetime

from ticketing.domain.activity import Activity
from ticketing.domain.enums import (
    ActivityStatus,
    NotificationType,
    RegistrationStatus,
    Role,
    SessionStatus,
    TicketStatus,
    VerifierStatus,
)
from ticketing.domain.registration import Registration, WaitlistEntry
from ticketing.domain.session import Session, TicketType
from ticketing.domain.support import Notification, OperationLog, SessionVerifier
from ticketing.domain.user import Organization, User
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

START = datetime(2026, 11, 15, 14, 0)
END = datetime(2026, 11, 15, 16, 0)
REG_OPEN = datetime(2026, 11, 1, 0, 0)
REG_CLOSE = datetime(2026, 11, 15, 12, 0)


def seed_org_and_user(conn) -> tuple[int, int]:
    org = Organization(name="星野文化")
    org_id = OrganizationRepository(conn).add(org)
    user = User(
        phone="13800138000",
        password_hash="hash",
        name="陈一帆",
        role=Role.ORGANIZER,
        org_id=org_id,
    )
    user_id = UserRepository(conn).add(user)
    return org_id, user_id


def seed_activity(conn) -> tuple[int, int]:
    org_id, user_id = seed_org_and_user(conn)
    activity = Activity(
        org_id=org_id,
        title="人工智能前沿讲坛",
        owner_id=user_id,
        created_at=START,
        updated_at=START,
    )
    activity_id = ActivityRepository(conn).add(activity)
    return activity_id, user_id


def test_user_roundtrip_keeps_locked_until(conn):
    repo = UserRepository(conn)
    user = User(
        phone="13900139000",
        password_hash="hash",
        name="刘浩然",
        role=Role.PARTICIPANT,
        locked_until=datetime(2026, 11, 15, 14, 30),
    )
    user_id = repo.add(user)

    loaded = repo.get(user_id)

    assert loaded is not None
    assert loaded.role is Role.PARTICIPANT
    assert loaded.locked_until == datetime(2026, 11, 15, 14, 30)


def test_user_update_persists_failure_count(conn):
    repo = UserRepository(conn)
    user = User(phone="13900139001", password_hash="hash", name="张三", role=Role.PARTICIPANT)
    repo.add(user)

    user.record_login_failure(START)
    repo.update(user)

    assert repo.get_by_phone("13900139001").fail_count == 1


def test_activity_roundtrip_and_status_filter(conn):
    activity_id, user_id = seed_activity(conn)
    repo = ActivityRepository(conn)
    activity = repo.get(activity_id)

    assert activity.status is ActivityStatus.DRAFT
    assert repo.list_by_status(ActivityStatus.DRAFT)[0].activity_id == activity_id

    activity.status = ActivityStatus.PUBLISHED
    activity.updated_at = END
    repo.update(activity)

    assert repo.list_published()[0].activity_id == activity_id
    assert repo.list_by_status(ActivityStatus.DRAFT) == []
    assert repo.list_by_org(activity.org_id)[0].owner_id == user_id


def test_session_and_ticket_quota_sum(conn):
    activity_id, _ = seed_activity(conn)
    sessions = SessionRepository(conn)
    tickets = TicketTypeRepository(conn)

    session = Session(
        activity_id=activity_id,
        start_time=START,
        end_time=END,
        venue="逸夫楼报告厅",
        capacity=200,
        reg_start_time=REG_OPEN,
        reg_deadline=REG_CLOSE,
    )
    session_id = sessions.add(session)
    tickets.add(TicketType(session_id=session_id, name="普通票", quota=120))
    tickets.add(TicketType(session_id=session_id, name="学生票", quota=60, price_cents=2000))

    loaded = sessions.get(session_id)
    assert loaded.status is SessionStatus.NOT_STARTED
    assert loaded.reg_deadline == REG_CLOSE
    assert tickets.quota_sum(session_id) == 180
    assert len(tickets.list_by_session(session_id)) == 2
    assert tickets.list_by_session(session_id)[1].price_cents == 2000
    assert tickets.list_by_session(session_id)[0].status is TicketStatus.ON_SALE


def test_registration_queries(conn):
    activity_id, user_id = seed_activity(conn)
    session_id = SessionRepository(conn).add(
        Session(
            activity_id=activity_id,
            start_time=START,
            end_time=END,
            venue="剧场",
            capacity=10,
            reg_start_time=REG_OPEN,
            reg_deadline=REG_CLOSE,
        )
    )
    ticket_id = TicketTypeRepository(conn).add(
        TicketType(session_id=session_id, name="普通票", quota=10)
    )
    repo = RegistrationRepository(conn)
    registration = Registration(
        user_id=user_id,
        session_id=session_id,
        ticket_type_id=ticket_id,
        request_no="req-1",
        created_at=START,
    )
    repo.add(registration)

    assert repo.find_active(user_id, session_id) is not None
    assert repo.find_by_request_no("req-1").reg_id == registration.reg_id
    assert repo.count_active_for_ticket(ticket_id) == 1

    registration.cancel(START)
    repo.update(registration)

    assert repo.find_active(user_id, session_id) is None
    assert repo.count_active_for_ticket(ticket_id) == 0
    assert repo.count_by_status(session_id, RegistrationStatus.CANCELLED) == 1


def test_waitlist_queue_numbers_increase(conn):
    activity_id, user_id = seed_activity(conn)
    session_id = SessionRepository(conn).add(
        Session(
            activity_id=activity_id,
            start_time=START,
            end_time=END,
            venue="剧场",
            capacity=1,
            reg_start_time=REG_OPEN,
            reg_deadline=REG_CLOSE,
        )
    )
    ticket_id = TicketTypeRepository(conn).add(
        TicketType(session_id=session_id, name="普通票", quota=1)
    )
    repo = WaitlistRepository(conn)

    other_user = User(
        phone="13900139002", password_hash="hash", name="李四", role=Role.PARTICIPANT
    )
    other_id = UserRepository(conn).add(other_user)

    first = WaitlistEntry(
        user_id=user_id,
        session_id=session_id,
        ticket_type_id=ticket_id,
        queue_no=repo.next_queue_no(session_id),
        created_at=START,
    )
    repo.add(first)
    second = WaitlistEntry(
        user_id=other_id,
        session_id=session_id,
        ticket_type_id=ticket_id,
        queue_no=repo.next_queue_no(session_id),
        created_at=START,
    )
    repo.add(second)

    assert first.queue_no == 1
    assert second.queue_no == 2
    assert repo.head_waiting(session_id).wait_id == first.wait_id
    assert repo.count_waiting(session_id) == 2
    assert repo.find_waiting(user_id, session_id).wait_id == first.wait_id


def test_support_tables_roundtrip(conn):
    activity_id, user_id = seed_activity(conn)
    session_id = SessionRepository(conn).add(
        Session(
            activity_id=activity_id,
            start_time=START,
            end_time=END,
            venue="剧场",
            capacity=10,
            reg_start_time=REG_OPEN,
            reg_deadline=REG_CLOSE,
        )
    )
    verifiers = VerifierRepository(conn)
    verifier = SessionVerifier(
        user_id=user_id, session_id=session_id, invite_token="token", expire_at=END
    )
    verifiers.add(verifier)

    loaded = verifiers.find(user_id, session_id)
    assert loaded.status is VerifierStatus.INVITED
    assert loaded.expire_at == END

    verifier.accept()
    verifiers.update(verifier)
    assert verifiers.find(user_id, session_id).status is VerifierStatus.ACTIVE

    notifications = NotificationRepository(conn)
    notice = Notification(user_id=user_id, type=NotificationType.REGISTER_SUCCESS, created_at=START)
    notifications.add(notice)
    notice.mark_sent(START)
    notifications.update(notice)

    assert notifications.list_by_user(user_id)[0].sent_at == START

    logs = LogRepository(conn)
    logs.add(
        OperationLog(action="APPROVE", target_type="ACTIVITY", target_id=1, created_at=START)
    )
    assert logs.list_recent()[0].action == "APPROVE"
