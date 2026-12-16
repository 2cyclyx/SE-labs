"""活动管理服务：活动、场次、票种的维护与审核流程。"""

from __future__ import annotations

from ticketing.application.dto import (
    ActivityDetail,
    SessionSpec,
    SessionView,
    TicketSpec,
    TicketView,
)
from ticketing.application.permissions import require_organizer_with_org, require_role
from ticketing.clock import Clock
from ticketing.domain.activity import Activity
from ticketing.domain.enums import ActivityStatus, NotificationType, RegistrationStatus, Role
from ticketing.domain.errors import RuleViolation
from ticketing.domain.session import Session, TicketType
from ticketing.domain.user import User
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    RegistrationRepository,
    SessionRepository,
    TicketTypeRepository,
    WaitlistRepository,
)


class ActivityService:
    """面向组织者与管理者的活动管理用例。"""

    def __init__(
        self,
        *,
        database: Database,
        activities: ActivityRepository,
        sessions: SessionRepository,
        tickets: TicketTypeRepository,
        registrations: RegistrationRepository,
        waitlists: WaitlistRepository,
        notifications,
        audit,
        clock: Clock,
    ) -> None:
        self._database = database
        self._activities = activities
        self._sessions = sessions
        self._tickets = tickets
        self._registrations = registrations
        self._waitlists = waitlists
        self._notifications = notifications
        self._audit = audit
        self._clock = clock

    # ---------- 组织者 ----------

    def create_activity(
        self, organizer: User, title: str, description: str = "", cover: str = ""
    ) -> Activity:
        """新建活动，初始为草稿。"""
        require_organizer_with_org(organizer, "创建活动")
        now = self._clock.now()
        activity = Activity(
            org_id=organizer.org_id,  # type: ignore[arg-type]
            title=title,
            owner_id=organizer.user_id,  # type: ignore[arg-type]
            description=description,
            cover=cover,
            created_at=now,
            updated_at=now,
        )
        with self._database.transaction():
            self._activities.add(activity)
        return activity

    def update_content(
        self, organizer: User, activity_id: int, title: str, description: str, cover: str
    ) -> Activity:
        """修改展示性内容，已发布活动也直接生效，不需要重新审核。"""
        activity = self._owned_activity(organizer, activity_id)
        activity.title = title
        activity.description = description
        activity.cover = cover
        activity.updated_at = self._clock.now()
        with self._database.transaction():
            self._activities.update(activity)
        return activity

    def add_session(
        self, organizer: User, activity_id: int, spec: SessionSpec
    ) -> Session:
        """为活动添加场次。"""
        self._owned_activity(organizer, activity_id)
        self._validate_session_times(spec)
        if spec.capacity <= 0:
            raise RuleViolation("场次容量必须大于 0")

        session = Session(
            activity_id=activity_id,
            start_time=spec.start_time,
            end_time=spec.end_time,
            venue=spec.venue,
            capacity=spec.capacity,
            reg_start_time=spec.reg_start_time,
            reg_deadline=spec.reg_deadline,
        )
        session.refresh_status(self._clock.now())
        with self._database.transaction():
            self._sessions.add(session)
        return session

    def update_session(
        self, organizer: User, session_id: int, spec: SessionSpec
    ) -> Session:
        """修改场次关键信息；已发布活动需要重新审核。"""
        session = self._owned_session(organizer, session_id)
        self._validate_session_times(spec)
        if spec.capacity <= 0:
            raise RuleViolation("场次容量必须大于 0")
        if spec.capacity < self._tickets.quota_sum(session_id):
            raise RuleViolation("容量不能小于各票种名额之和")

        session.start_time = spec.start_time
        session.end_time = spec.end_time
        session.venue = spec.venue
        session.capacity = spec.capacity
        session.reg_start_time = spec.reg_start_time
        session.reg_deadline = spec.reg_deadline
        session.refresh_status(self._clock.now())

        with self._database.transaction():
            self._sessions.update(session)
            self._reaudit_if_published(session.activity_id)
        return session

    def add_ticket_type(
        self, organizer: User, session_id: int, spec: TicketSpec
    ) -> TicketType:
        """添加票种，校验各票种名额之和不超过场次容量。"""
        session = self._owned_session(organizer, session_id)
        if spec.quota <= 0:
            raise RuleViolation("票种名额必须大于 0")
        if self._tickets.quota_sum(session_id) + spec.quota > session.capacity:
            raise RuleViolation("票种名额之和超过场次容量")

        ticket = TicketType(
            session_id=session_id,
            name=spec.name,
            quota=spec.quota,
            price_cents=spec.price_cents,
            required_fields=spec.required_fields,
        )
        with self._database.transaction():
            self._tickets.add(ticket)
            self._reaudit_if_published(session.activity_id)
        return ticket

    def submit_audit(self, organizer: User, activity_id: int) -> Activity:
        """提交审核，要求场次与票种齐备。"""
        activity = self._owned_activity(organizer, activity_id)
        session_list = self._sessions.list_by_activity(activity_id)
        if not session_list:
            raise RuleViolation("请先添加场次")
        if any(not self._tickets.list_by_session(item.session_id) for item in session_list):
            raise RuleViolation("每个场次至少需要一个票种")

        activity.submit_audit()
        activity.updated_at = self._clock.now()
        with self._database.transaction():
            self._activities.update(activity)
            self._audit.record(organizer.user_id, "SUBMIT_AUDIT", "ACTIVITY", activity_id)
        return activity

    def list_for_organizer(self, organizer: User) -> list[Activity]:
        """组织者自己的活动。"""
        require_organizer_with_org(organizer, "查看活动")
        return self._activities.list_by_org(organizer.org_id)  # type: ignore[arg-type]

    # ---------- 管理员 ----------

    def audit(self, admin: User, activity_id: int, approved: bool, reason: str = "") -> Activity:
        """审核活动；驳回必须填写原因。"""
        require_role(admin, Role.ADMIN, "审核活动")
        with self._database.transaction():
            activity = self._get_activity(activity_id)
            if approved:
                activity.approve()
            else:
                if not reason.strip():
                    raise RuleViolation("驳回必须填写原因")
                activity.reject(reason.strip())
            activity.updated_at = self._clock.now()
            self._activities.update(activity)
            self._audit.record(
                admin.user_id,
                "APPROVE_ACTIVITY" if approved else "REJECT_ACTIVITY",
                "ACTIVITY",
                activity_id,
            )
            if approved:
                self._notifications.notify(
                    activity.owner_id, NotificationType.ACTIVITY_CHANGED, activity_id
                )
        return activity

    def cancel_activity(self, admin: User, activity_id: int) -> Activity:
        """取消活动：场次取消、报名失效、候补清空，并通知所有人。"""
        require_role(admin, Role.ADMIN, "取消活动")
        with self._database.transaction():
            activity = self._get_activity(activity_id)
            activity.cancel()
            activity.updated_at = self._clock.now()
            self._activities.update(activity)

            for session in self._sessions.list_by_activity(activity_id):
                session.cancel()
                self._sessions.update(session)
                self._invalidate_session_registrations(session, activity_id)
                self._expire_session_waitlist(session, activity_id)

            self._audit.record(admin.user_id, "CANCEL_ACTIVITY", "ACTIVITY", activity_id)
        return activity

    def list_pending(self, admin: User) -> list[Activity]:
        """待审核队列。"""
        require_role(admin, Role.ADMIN, "查看待审核活动")
        return self._activities.list_by_status(ActivityStatus.PENDING)

    # ---------- 查询 ----------

    def detail(self, activity_id: int) -> ActivityDetail:
        """活动详情，含场次、票种与剩余名额。"""
        activity = self._get_activity(activity_id)
        session_views = []
        for session in self._sessions.list_by_activity(activity_id):
            ticket_views = []
            for ticket in self._tickets.list_by_session(session.session_id):  # type: ignore[arg-type]
                sold = self._registrations.count_active_for_ticket(ticket.ticket_type_id)  # type: ignore[arg-type]
                ticket_views.append(TicketView(ticket=ticket, remaining=ticket.remaining(sold)))
            session_views.append(
                SessionView(
                    session=session,
                    tickets=ticket_views,
                    confirmed=self._confirmed_count(session.session_id),  # type: ignore[arg-type]
                    remaining=sum(item.remaining for item in ticket_views),
                )
            )
        return ActivityDetail(activity=activity, sessions=session_views)

    def list_published(self) -> list[Activity]:
        """参与者可报名的活动。"""
        return self._activities.list_published()

    # ---------- 内部 ----------

    def _confirmed_count(self, session_id: int) -> int:
        return sum(
            self._registrations.count_by_status(session_id, status)
            for status in (
                RegistrationStatus.CONFIRMED,
                RegistrationStatus.CHECKED_IN,
                RegistrationStatus.ABSENT,
            )
        )

    def _invalidate_session_registrations(self, session: Session, activity_id: int) -> None:
        for registration in self._registrations.list_by_session(session.session_id):  # type: ignore[arg-type]
            if registration.status is RegistrationStatus.CONFIRMED:
                registration.invalidate()
                self._registrations.update(registration)
                self._notifications.notify(
                    registration.user_id, NotificationType.ACTIVITY_CANCELLED, activity_id
                )

    def _expire_session_waitlist(self, session: Session, activity_id: int) -> None:
        for entry in self._waitlists.list_waiting(session.session_id):  # type: ignore[arg-type]
            entry.expire()
            self._waitlists.update(entry)
            self._notifications.notify(
                entry.user_id, NotificationType.ACTIVITY_CANCELLED, activity_id
            )

    def _reaudit_if_published(self, activity_id: int) -> None:
        activity = self._get_activity(activity_id)
        if activity.status is ActivityStatus.PUBLISHED:
            activity.submit_audit()
            activity.updated_at = self._clock.now()
            self._activities.update(activity)

    def _get_activity(self, activity_id: int) -> Activity:
        activity = self._activities.get(activity_id)
        if activity is None:
            raise RuleViolation("活动不存在")
        return activity

    def _owned_activity(self, organizer: User, activity_id: int) -> Activity:
        require_organizer_with_org(organizer, "管理活动")
        activity = self._get_activity(activity_id)
        if activity.owner_id != organizer.user_id:
            raise RuleViolation("无权操作其他组织者的活动")
        return activity

    def _owned_session(self, organizer: User, session_id: int) -> Session:
        require_organizer_with_org(organizer, "管理场次")
        session = self._sessions.get(session_id)
        if session is None:
            raise RuleViolation("场次不存在")
        self._owned_activity(organizer, session.activity_id)
        return session

    @staticmethod
    def _validate_session_times(spec: SessionSpec) -> None:
        if not spec.reg_start_time < spec.reg_deadline <= spec.start_time < spec.end_time:
            raise RuleViolation("时间需满足：报名开始 < 报名截止 ≤ 场次开始 < 场次结束")
