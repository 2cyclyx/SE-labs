"""实验四集成测试：自底向上覆盖数据库、仓储与应用服务。

按集成顺序分为 5 级，跨 10 个以上模块：
数据库与事务 → 仓储 → 认证 → 活动管理 → 通知/审计 → 报名 → 候补 → 调度 → 核销 → 统计/导出。
"""

# pylint: disable=redefined-outer-name,unused-import

from __future__ import annotations

import csv
import sqlite3
from datetime import timedelta

import pytest

from test_services import (
    NOW,
    REG_CLOSE,
    REG_OPEN,
    SESSION_END,
    SESSION_START,
    add_verifier,
    publish_activity,
    register,
    world,  # noqa: F401
)
from ticketing.application.checkin_service import make_checkin_code
from ticketing.application.dto import SessionSpec, TicketSpec
from ticketing.domain.activity import Activity
from ticketing.domain.enums import (
    ActivityStatus,
    RegistrationStatus,
    Role,
    WaitlistStatus,
)
from ticketing.domain.errors import AuthenticationError
from ticketing.domain.user import User


def add_participant(world, phone: str, name: str):
    """注册一个新的参与者。"""
    return world.auth.register_participant(phone, "pass1234", name)


def test_integration_database_and_repositories(world):
    """第 1 级：数据库事务与仓储读写。"""
    activity = Activity(
        org_id=world.organizer.org_id,
        title="仓储层测试",
        owner_id=world.organizer.user_id,
        created_at=NOW,
        updated_at=NOW,
    )
    world.activities_repo.add(activity)
    loaded = world.activities_repo.get(activity.activity_id)
    assert loaded is not None
    assert loaded.title == "仓储层测试"
    assert loaded.status is ActivityStatus.DRAFT

    with pytest.raises(sqlite3.IntegrityError):
        with world.database.transaction():
            world.users.add(
                User(
                    phone="13800138000",
                    password_hash="x",
                    name="重复手机号",
                    role=Role.PARTICIPANT,
                )
            )
    assert world.users.get_by_phone("13800138000").name == "刘浩然"


def test_integration_auth_activity_audit_flow(world):
    """第 2 级：认证、活动管理、通知与审计。"""
    newcomer = world.auth.register_participant("13800138009", "pass1234", "新用户")
    assert world.auth.login("13800138009", "pass1234").user_id == newcomer.user_id
    with pytest.raises(AuthenticationError):
        world.auth.login("13800138009", "wrong-password")

    activity = world.activities.create_activity(world.organizer, "集成测试活动", "描述")
    session = world.activities.add_session(
        world.organizer,
        activity.activity_id,
        SessionSpec(SESSION_START, SESSION_END, "报告厅", 10, REG_OPEN, REG_CLOSE),
    )
    world.activities.add_ticket_type(
        world.organizer, session.session_id, TicketSpec("普通票", 0, 5)
    )
    world.activities.submit_audit(world.organizer, activity.activity_id)
    assert world.activities_repo.get(activity.activity_id).status is ActivityStatus.PENDING

    world.activities.audit(world.admin, activity.activity_id, True)

    assert world.activities_repo.get(activity.activity_id).status is ActivityStatus.PUBLISHED
    assert any(
        log.action == "APPROVE_ACTIVITY" and log.target_id == activity.activity_id
        for log in world.audit.recent()
    )
    assert any(
        notice.target_id == activity.activity_id
        for notice in world.notifications.list_for_user(world.organizer.user_id)
    )


def test_integration_registration_waitlist_scheduler_flow(world):
    """第 3 级：报名、候补递补与调度超时。"""
    _, session_id, ticket_id = publish_activity(world, quota=1)
    first = register(world, world.participant, session_id, ticket_id)
    li = add_participant(world, "13800138001", "李四")
    wang = add_participant(world, "13800138002", "王五")
    li_entry = world.waitlists.enqueue(li, session_id, ticket_id)
    wang_entry = world.waitlists.enqueue(wang, session_id, ticket_id)

    world.registrations.cancel(world.participant, first.reg_id)

    assert world.waitlists_repo.get(li_entry.wait_id).confirm_deadline == NOW + timedelta(
        hours=1
    )
    assert world.waitlists_repo.get(wang_entry.wait_id).confirm_deadline is None

    world.clock.advance(timedelta(hours=2))
    world.scheduler.tick()

    assert world.waitlists_repo.get(li_entry.wait_id).status is WaitlistStatus.EXPIRED
    assert world.waitlists_repo.get(wang_entry.wait_id).confirm_deadline == (
        world.clock.now() + timedelta(hours=1)
    )

    promoted = world.waitlists.confirm(wang, wang_entry.wait_id)
    assert promoted.status is RegistrationStatus.CONFIRMED
    assert world.waitlists_repo.get(wang_entry.wait_id).status is WaitlistStatus.PROMOTED
    assert world.registrations.my_registration(wang, session_id).reg_id == promoted.reg_id


def test_integration_checkin_statistics_export_flow(world, tmp_path):
    """第 4 级：核销、统计与名单导出。"""
    activity, session_id, ticket_id = publish_activity(world, quota=2)
    registration = register(world, world.participant, session_id, ticket_id)
    verifier = add_verifier(world, session_id)

    code = make_checkin_code(registration.reg_id, registration.request_no)
    first = world.checkin.check_in(verifier, session_id, code)
    assert first.duplicate is False
    assert first.user_name == "刘浩然"
    second = world.checkin.check_in(verifier, session_id, code)
    assert second.duplicate is True
    assert second.checked_in_at == first.checked_in_at

    roster = world.checkin.session_roster(verifier, session_id)
    assert len(roster) == 1
    assert roster[0].status is RegistrationStatus.CHECKED_IN

    summary = world.statistics.session_summaries(activity.activity_id)[0]
    assert summary.confirmed == 1
    assert summary.checked_in == 1
    assert summary.check_in_rate == 1.0

    paths = world.export.export_session(session_id, tmp_path)
    assert len(paths) == 1
    with paths[0].open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0][0] == "姓名"
    assert rows[1][0] == "刘浩然"
    assert rows[1][-1] == "已核销"


def test_integration_scheduler_finishes_activity_flow(world):
    """第 5 级：调度收尾（缺席标记、活动结束）与统计。"""
    activity, session_id, ticket_id = publish_activity(world, quota=2)
    registration = register(world, world.participant, session_id, ticket_id)

    world.clock.advance(timedelta(days=20))
    report = world.scheduler.tick()

    assert report.marked_absent == 1
    assert report.finished_activities == 1
    assert world.registrations_repo.get(registration.reg_id).status is RegistrationStatus.ABSENT
    assert world.activities_repo.get(activity.activity_id).status is ActivityStatus.FINISHED
    summary = world.statistics.session_summaries(activity.activity_id)[0]
    assert summary.absent == 1
    assert summary.confirmed == 1
    assert summary.check_in_rate == 0.0
