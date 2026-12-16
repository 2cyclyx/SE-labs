"""实验四单元测试：报名与候补递补子功能。

复用 test_services 中的 world 夹具与辅助函数，重点覆盖边界与异常分支。
"""

# pylint: disable=redefined-outer-name,unused-import

from __future__ import annotations

from datetime import timedelta

import pytest

from test_services import NOW, publish_activity, register, world  # noqa: F401
from ticketing.domain.enums import RegistrationStatus, WaitlistStatus
from ticketing.domain.errors import (
    DuplicateRegistration,
    InvalidTransition,
    RegistrationClosed,
    RuleViolation,
)


def add_participant(world, phone: str, name: str):
    """在当前夹具中注册一个新的参与者。"""
    return world.auth.register_participant(phone, "pass1234", name)


def test_register_persists_registration_and_builds_view(world):
    activity, session_id, ticket_id = publish_activity(world)

    registration = register(world, world.participant, session_id, ticket_id)

    assert registration.status is RegistrationStatus.CONFIRMED
    assert (
        world.registrations.my_registration(world.participant, session_id).reg_id
        == registration.reg_id
    )
    views = world.registrations.my_registrations(world.participant)
    assert len(views) == 1
    assert views[0].activity.activity_id == activity.activity_id
    assert views[0].ticket.ticket_type_id == ticket_id


def test_register_unknown_session_rejected(world):
    _, session_id, ticket_id = publish_activity(world)

    with pytest.raises(RuleViolation, match="场次不存在"):
        world.registrations.register(world.participant, session_id + 999, ticket_id, "req-x")


def test_register_ticket_from_other_session_rejected(world):
    _, session_id, _ = publish_activity(world)
    _, _, other_ticket_id = publish_activity(world)

    with pytest.raises(RuleViolation, match="票种不属于该场次"):
        world.registrations.register(world.participant, session_id, other_ticket_id, "req-x")


def test_register_exactly_after_24_hour_cooldown_succeeds(world):
    _, session_id, ticket_id = publish_activity(world)
    first = register(world, world.participant, session_id, ticket_id)
    world.registrations.cancel(world.participant, first.reg_id)

    world.clock.advance(timedelta(hours=24))
    again = register(world, world.participant, session_id, ticket_id, request_no="req-2")

    assert again.status is RegistrationStatus.CONFIRMED


def test_cancel_other_users_or_missing_registration_rejected(world):
    _, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)
    other = add_participant(world, "13800138001", "李四")

    with pytest.raises(RuleViolation, match="报名记录不存在"):
        world.registrations.cancel(other, registration.reg_id)
    with pytest.raises(RuleViolation, match="报名记录不存在"):
        world.registrations.cancel(world.participant, 99999)


def test_cancel_after_session_start_rejected(world):
    _, session_id, ticket_id = publish_activity(world)
    registration = register(world, world.participant, session_id, ticket_id)

    world.clock.advance(timedelta(days=20))
    with pytest.raises(RuleViolation, match="场次已开始"):
        world.registrations.cancel(world.participant, registration.reg_id)


def test_enqueue_when_quota_available_rejected(world):
    _, session_id, ticket_id = publish_activity(world, quota=2)

    with pytest.raises(RuleViolation, match="该票种仍有名额"):
        world.waitlists.enqueue(world.participant, session_id, ticket_id)


def test_enqueue_unknown_session_or_foreign_ticket_rejected(world):
    _, session_id, ticket_id = publish_activity(world, quota=2)
    _, _, other_ticket_id = publish_activity(world, quota=2)

    with pytest.raises(RuleViolation, match="场次不存在"):
        world.waitlists.enqueue(world.participant, 99999, ticket_id)
    with pytest.raises(RuleViolation, match="票种不属于该场次"):
        world.waitlists.enqueue(world.participant, session_id, other_ticket_id)


def test_enqueue_rejects_active_registration(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    register(world, world.participant, session_id, ticket_id)

    with pytest.raises(DuplicateRegistration):
        world.waitlists.enqueue(world.participant, session_id, ticket_id)


def test_enqueue_rejects_duplicate_waitlist_entry(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    register(world, world.participant, session_id, ticket_id)
    other = add_participant(world, "13800138001", "李四")

    entry = world.waitlists.enqueue(other, session_id, ticket_id)
    assert entry.queue_no == 1
    with pytest.raises(RuleViolation, match="你已在候补队列中"):
        world.waitlists.enqueue(other, session_id, ticket_id)


def test_enqueue_after_registration_deadline_closed(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)

    world.clock.advance(timedelta(days=15))
    with pytest.raises(RegistrationClosed):
        world.waitlists.enqueue(world.participant, session_id, ticket_id)


def test_confirm_other_users_or_missing_entry_rejected(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    register(world, world.participant, session_id, ticket_id)
    owner = add_participant(world, "13800138001", "李四")
    stranger = add_participant(world, "13800138002", "王五")
    entry = world.waitlists.enqueue(owner, session_id, ticket_id)

    with pytest.raises(RuleViolation, match="候补记录不存在"):
        world.waitlists.confirm(stranger, entry.wait_id)
    with pytest.raises(RuleViolation, match="候补记录不存在"):
        world.waitlists.confirm(owner, 99999)


def test_confirm_promoted_entry_rejected(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    first = register(world, world.participant, session_id, ticket_id)
    other = add_participant(world, "13800138001", "李四")
    entry = world.waitlists.enqueue(other, session_id, ticket_id)
    world.registrations.cancel(world.participant, first.reg_id)

    world.waitlists.confirm(other, entry.wait_id)
    with pytest.raises(InvalidTransition):
        world.waitlists.confirm(other, entry.wait_id)


def test_confirm_after_deadline_rejected(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    first = register(world, world.participant, session_id, ticket_id)
    other = add_participant(world, "13800138001", "李四")
    entry = world.waitlists.enqueue(other, session_id, ticket_id)
    world.registrations.cancel(world.participant, first.reg_id)

    world.clock.advance(timedelta(hours=2))
    with pytest.raises(RuleViolation, match="确认已超时"):
        world.waitlists.confirm(other, entry.wait_id)


def test_cancel_waitlist_entry(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    register(world, world.participant, session_id, ticket_id)
    owner = add_participant(world, "13800138001", "李四")
    stranger = add_participant(world, "13800138002", "王五")
    entry = world.waitlists.enqueue(owner, session_id, ticket_id)

    world.waitlists.cancel(owner, entry.wait_id)

    assert world.waitlists_repo.get(entry.wait_id).status is WaitlistStatus.CANCELLED
    with pytest.raises(RuleViolation, match="候补记录不存在"):
        world.waitlists.cancel(stranger, entry.wait_id)


def test_waitlist_positions_update_after_cancel(world):
    activity, session_id, ticket_id = publish_activity(world, quota=1)
    register(world, world.participant, session_id, ticket_id)
    first = add_participant(world, "13800138001", "李四")
    second = add_participant(world, "13800138002", "王五")
    first_entry = world.waitlists.enqueue(first, session_id, ticket_id)
    world.waitlists.enqueue(second, session_id, ticket_id)

    first_views = world.waitlists.my_waitlist(first)
    second_views = world.waitlists.my_waitlist(second)
    assert [view.position for view in first_views] == [1]
    assert [view.position for view in second_views] == [2]
    assert second_views[0].activity.activity_id == activity.activity_id

    world.waitlists.cancel(first, first_entry.wait_id)
    assert world.waitlists.my_waitlist(first) == []
    assert world.waitlists.my_waitlist(second)[0].position == 1


def test_expire_timeout_notifies_next_waiter(world):
    _, session_id, ticket_id = publish_activity(world, quota=1)
    first = register(world, world.participant, session_id, ticket_id)
    head = add_participant(world, "13800138001", "李四")
    nxt = add_participant(world, "13800138002", "王五")
    head_entry = world.waitlists.enqueue(head, session_id, ticket_id)
    next_entry = world.waitlists.enqueue(nxt, session_id, ticket_id)
    world.registrations.cancel(world.participant, first.reg_id)

    assert world.waitlists_repo.get(head_entry.wait_id).confirm_deadline == NOW + timedelta(
        hours=1
    )
    world.clock.advance(timedelta(hours=2))
    world.scheduler.tick()

    assert world.waitlists_repo.get(head_entry.wait_id).status is WaitlistStatus.EXPIRED
    assert world.waitlists_repo.get(next_entry.wait_id).confirm_deadline == (
        world.clock.now() + timedelta(hours=1)
    )
