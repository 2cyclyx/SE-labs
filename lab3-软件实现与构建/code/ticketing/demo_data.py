"""演示数据。

首次运行时可通过 ``python -m ticketing --seed-demo`` 写入，
用于界面展示、报告截图与手工验收；重复执行不会重复写入。
"""

from __future__ import annotations

from datetime import datetime, timedelta

from ticketing.application.dto import SessionSpec, TicketSpec
from ticketing.bootstrap import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_PHONE
from ticketing.context import AppContext
from ticketing.domain.errors import DomainError


def seed_demo(context: AppContext) -> bool:
    """写入一套演示数据；已有活动时返回 False。"""
    if context.activities.list_published():
        return False

    admin = context.auth.login(DEFAULT_ADMIN_PHONE, DEFAULT_ADMIN_PASSWORD)
    organizer = _ensure_organizer(context, admin)
    participant = _ensure_participant(context, "13800138000", "刘浩然")
    other = _ensure_participant(context, "13800138001", "李四")
    now = datetime.now()

    _, lecture_session, normal_ticket = _build_lecture(
        context, organizer, admin, now
    )
    context.registrations.register(
        participant, lecture_session.session_id, normal_ticket.ticket_type_id, "demo-lecture-1"
    )

    verifier_record = context.verifiers.invite(
        organizer, lecture_session.session_id, "王敏", "13200000000"
    )
    context.verifiers.accept(verifier_record.invite_token, "check123")

    _build_sold_out_drama(context, organizer, admin, participant, other, now=now)
    _build_pending_activity(context, organizer, now)
    return True


def _ensure_organizer(context: AppContext, admin):
    try:
        return context.auth.login("13100000000", "org123456")
    except DomainError:
        return context.auth.create_organizer(
            admin,
            org_name="星野文化",
            qualification="营业执照",
            phone="13100000000",
            password="org123456",
            name="陈一帆",
        )


def _ensure_participant(context: AppContext, phone: str, name: str):
    try:
        return context.auth.login(phone, "pass1234")
    except DomainError:
        return context.auth.register_participant(phone, "pass1234", name)


def _build_lecture(context: AppContext, organizer, admin, now: datetime):
    activity = context.activities.create_activity(
        organizer,
        "人工智能前沿讲坛 · 第三期",
        "两位学者围绕多模态理解与推理评测做主题分享，并设置自由问答。",
    )
    session = context.activities.add_session(
        organizer,
        activity.activity_id,
        SessionSpec(
            start_time=now + timedelta(days=7, hours=5),
            end_time=now + timedelta(days=7, hours=7),
            venue="逸夫楼报告厅",
            capacity=200,
            reg_start_time=now - timedelta(days=3),
            reg_deadline=now + timedelta(days=7, hours=2),
        ),
    )
    normal = context.activities.add_ticket_type(
        organizer, session.session_id, TicketSpec("普通票", 0, 150)
    )
    context.activities.add_ticket_type(
        organizer, session.session_id, TicketSpec("学生票", 0, 50, "学号")
    )
    context.activities.submit_audit(organizer, activity.activity_id)
    context.activities.audit(admin, activity.activity_id, True)
    return activity, session, normal


def _build_sold_out_drama(context, organizer, admin, participant, other, *, now):
    activity = context.activities.create_activity(
        organizer,
        "毕业季话剧《长夜将尽》",
        "戏剧社年度毕业演出，自由入座，名额有限。",
    )
    session = context.activities.add_session(
        organizer,
        activity.activity_id,
        SessionSpec(
            start_time=now + timedelta(days=10, hours=12),
            end_time=now + timedelta(days=10, hours=14),
            venue="大学生活动中心 · 剧场",
            capacity=1,
            reg_start_time=now - timedelta(days=1),
            reg_deadline=now + timedelta(days=10, hours=10),
        ),
    )
    ticket = context.activities.add_ticket_type(
        organizer, session.session_id, TicketSpec("学生票", 6000, 1)
    )
    context.activities.submit_audit(organizer, activity.activity_id)
    context.activities.audit(admin, activity.activity_id, True)

    context.registrations.register(
        participant, session.session_id, ticket.ticket_type_id, "demo-drama-1"
    )
    context.waitlists.enqueue(other, session.session_id, ticket.ticket_type_id)


def _build_pending_activity(context, organizer, now):
    activity = context.activities.create_activity(
        organizer,
        "新生歌手大赛决赛",
        "面向全校新生的歌唱比赛决赛，设观众席与选手亲友席。",
    )
    session = context.activities.add_session(
        organizer,
        activity.activity_id,
        SessionSpec(
            start_time=now + timedelta(days=14),
            end_time=now + timedelta(days=14, hours=2),
            venue="大学生活动中心 · 剧场",
            capacity=300,
            reg_start_time=now + timedelta(days=1),
            reg_deadline=now + timedelta(days=14),
        ),
    )
    context.activities.add_ticket_type(
        organizer, session.session_id, TicketSpec("普通票", 0, 300)
    )
    context.activities.submit_audit(organizer, activity.activity_id)
