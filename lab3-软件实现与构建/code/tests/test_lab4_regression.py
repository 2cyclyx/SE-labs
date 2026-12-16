"""实验四缺陷修复回归测试。"""

# pylint: disable=redefined-outer-name,unused-import

from __future__ import annotations

import string

import pytest

from test_services import (
    REG_CLOSE,
    REG_OPEN,
    SESSION_END,
    SESSION_START,
    publish_activity,
    register,
    world,  # noqa: F401
)
from ticketing.application.dto import SessionSpec, TicketSpec
from ticketing.application.verifier_service import VerifierService
from ticketing.domain.errors import AuthenticationError, RuleViolation
from ticketing.security import hash_password, verify_password


def add_participant(world, phone: str, name: str):
    """注册一个新的参与者。"""
    return world.auth.register_participant(phone, "pass1234", name)


def test_verify_password_returns_false_for_malformed_stored_hash():
    valid = hash_password("secret")
    assert verify_password("secret", valid) is True
    assert verify_password("wrong", valid) is False
    for malformed in (
        "pbkdf2_sha256$q$00$00",
        "pbkdf2_sha256$1000$zz$00",
        "pbkdf2_sha256$0$00$00",
        "pbkdf2_sha256$1$00$00",
        "!",
    ):
        assert verify_password("secret", malformed) is False


def test_waitlist_confirm_requires_notification(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    first = register(world, world.participant, session_id, ticket_id)
    head = add_participant(world, "13800138001", "李四")
    second = add_participant(world, "13800138002", "王五")
    head_entry = world.waitlists.enqueue(head, session_id, ticket_id)
    second_entry = world.waitlists.enqueue(second, session_id, ticket_id)
    world.registrations.cancel(world.participant, first.reg_id)

    with pytest.raises(RuleViolation, match="尚未收到递补通知"):
        world.waitlists.confirm(second, second_entry.wait_id)

    assert world.waitlists.confirm(head, head_entry.wait_id).reg_id is not None


def test_cancel_notifies_waitlist_of_freed_ticket_type(world):
    activity = world.activities.create_activity(world.organizer, "双票种活动")
    session = world.activities.add_session(
        world.organizer,
        activity.activity_id,
        SessionSpec(SESSION_START, SESSION_END, "报告厅", 2, REG_OPEN, REG_CLOSE),
    )
    ticket_a = world.activities.add_ticket_type(
        world.organizer, session.session_id, TicketSpec("票 A", 0, 1)
    )
    ticket_b = world.activities.add_ticket_type(
        world.organizer, session.session_id, TicketSpec("票 B", 0, 1)
    )
    world.activities.submit_audit(world.organizer, activity.activity_id)
    world.activities.audit(world.admin, activity.activity_id, True)
    holder_b = add_participant(world, "13800138003", "赵六")
    waiter_b = add_participant(world, "13800138001", "李四")
    waiter_a = add_participant(world, "13800138002", "王五")
    registration_a = register(
        world, world.participant, session.session_id, ticket_a.ticket_type_id, "req-a"
    )
    register(
        world,
        holder_b,
        session.session_id,
        ticket_b.ticket_type_id,
        "req-b",
    )
    entry_b = world.waitlists.enqueue(waiter_b, session.session_id, ticket_b.ticket_type_id)
    entry_a = world.waitlists.enqueue(waiter_a, session.session_id, ticket_a.ticket_type_id)

    world.registrations.cancel(world.participant, registration_a.reg_id)

    assert world.waitlists_repo.get(entry_a.wait_id).confirm_deadline is not None
    assert world.waitlists_repo.get(entry_b.wait_id).confirm_deadline is None
    assert world.waitlists.confirm(waiter_a, entry_a.wait_id).reg_id is not None


def test_update_session_rejects_non_positive_capacity(world):
    activity = world.activities.create_activity(world.organizer, "容量校验")
    session = world.activities.add_session(
        world.organizer,
        activity.activity_id,
        SessionSpec(SESSION_START, SESSION_END, "报告厅", 5, REG_OPEN, REG_CLOSE),
    )
    for capacity in (0, -1):
        with pytest.raises(RuleViolation, match="场次容量必须大于 0"):
            world.activities.update_session(
                world.organizer,
                session.session_id,
                SessionSpec(SESSION_START, SESSION_END, "报告厅", capacity, REG_OPEN, REG_CLOSE),
            )
    assert world.sessions_repo.get(session.session_id).capacity == 5


def test_register_request_no_with_sql_metacharacters(world):
    _, session_id, ticket_id = publish_activity(world, quota=2)
    request_no = "req' OR '1'='1"
    registration = register(world, world.participant, session_id, ticket_id, request_no)

    assert registration.reg_id is not None
    found = world.registrations_repo.find_by_request_no(request_no)
    assert found is not None and found.reg_id == registration.reg_id
    assert world.registrations_repo.find_by_request_no("' OR '1'='1") is None


def test_export_sanitizes_activity_title(world, tmp_path):
    activity, session_id, ticket_id = publish_activity(world)
    register(world, world.participant, session_id, ticket_id)
    world.activities.update_content(
        world.organizer, activity.activity_id, "A/B\\C:..", "描述", ""
    )

    paths = world.export.export_session(session_id, tmp_path)

    assert len(paths) == 1
    assert paths[0].parent == tmp_path
    assert "/" not in paths[0].name and "\\" not in paths[0].name and ":" not in paths[0].name


def test_login_unknown_phone_raises_authentication_error(world):
    with pytest.raises(AuthenticationError):
        world.auth.login("13999999999", "whatever")


def test_invite_token_is_hex_string(world):
    _, session_id, _ = publish_activity(world)
    service = VerifierService(
        database=world.database,
        users=world.users,
        verifiers=world.verifiers_repo,
        sessions=world.sessions_repo,
        activities=world.activities_repo,
        clock=world.clock,
    )

    record = service.invite(world.organizer, session_id, "王敏", "13200000000")
    user = service.accept(record.invite_token, "check123")

    assert len(record.invite_token) == 16
    assert all(char in string.hexdigits for char in record.invite_token)
    assert user.status == "ACTIVE"
