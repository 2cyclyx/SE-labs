"""报名服务。"""

from __future__ import annotations

from datetime import timedelta

from ticketing.application.dto import RegistrationView
from ticketing.clock import Clock
from ticketing.domain.enums import NotificationType, SessionStatus
from ticketing.domain.errors import DuplicateRegistration, RegistrationClosed, RuleViolation
from ticketing.domain.registration import Registration
from ticketing.domain.user import User
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    RegistrationRepository,
    SessionRepository,
    TicketTypeRepository,
)

CANCEL_COOLDOWN = timedelta(hours=24)


class RegistrationService:
    """报名与取消报名。"""

    def __init__(
        self,
        *,
        database: Database,
        registrations: RegistrationRepository,
        sessions: SessionRepository,
        tickets: TicketTypeRepository,
        activities: ActivityRepository,
        waitlists,
        notifications,
        audit,
        clock: Clock,
    ) -> None:
        self._database = database
        self._registrations = registrations
        self._sessions = sessions
        self._tickets = tickets
        self._activities = activities
        self._waitlists = waitlists
        self._notifications = notifications
        self._audit = audit
        self._clock = clock

    def register(
        self,
        user: User,
        session_id: int,
        ticket_type_id: int,
        request_no: str,
    ) -> Registration:
        """提交报名。同一 request_no 重复提交返回首次结果，保证幂等。"""
        with self._database.transaction():
            existing = self._registrations.find_by_request_no(request_no)
            if existing is not None:
                return existing

            session = self._sessions.get(session_id)
            if session is None:
                raise RuleViolation("场次不存在")
            now = self._clock.now()
            if session.status is SessionStatus.CANCELLED or not session.is_registerable(now):
                raise RegistrationClosed()
            if self._registrations.find_active(user.user_id, session_id) is not None:
                raise DuplicateRegistration()
            self._ensure_cooldown_passed(user, session_id, now)

            ticket = self._tickets.get(ticket_type_id)
            if ticket is None or ticket.session_id != session_id:
                raise RuleViolation("票种不属于该场次")
            sold = self._registrations.count_active_for_ticket(ticket_type_id)
            ticket.ensure_sellable(ticket.remaining(sold))

            registration = Registration(
                user_id=user.user_id,  # type: ignore[arg-type]
                session_id=session_id,
                ticket_type_id=ticket_type_id,
                request_no=request_no,
                created_at=now,
            )
            self._registrations.add(registration)
            self._notifications.notify(
                user.user_id, NotificationType.REGISTER_SUCCESS, registration.reg_id
            )
            self._audit.record(
                user.user_id, "REGISTER", "REGISTRATION", registration.reg_id
            )
        return registration

    def cancel(self, user: User, reg_id: int) -> None:
        """取消报名；名额释放后通知候补队首。"""
        with self._database.transaction():
            registration = self._registrations.get(reg_id)
            if registration is None or registration.user_id != user.user_id:
                raise RuleViolation("报名记录不存在")
            session = self._sessions.get(registration.session_id)
            now = self._clock.now()
            if session is not None and now >= session.start_time:
                raise RuleViolation("场次已开始，不能取消报名")

            registration.cancel(now)
            self._registrations.update(registration)
            self._waitlists.notify_head(
                registration.session_id, registration.ticket_type_id
            )
            self._audit.record(
                user.user_id, "CANCEL_REGISTRATION", "REGISTRATION", reg_id
            )

    def my_registration(self, user: User, session_id: int) -> Registration | None:
        """当前用户在某场次的有效报名，没有则返回 None。"""
        return self._registrations.find_active(user.user_id, session_id)  # type: ignore[arg-type]

    def my_registrations(self, user: User) -> list[RegistrationView]:
        """我的报名记录，附带场次、活动与票种信息。"""
        views = []
        for registration in self._registrations.list_by_user(user.user_id):  # type: ignore[arg-type]
            session = self._sessions.get(registration.session_id)
            activity = (
                self._activities.get(session.activity_id) if session is not None else None
            )
            ticket = self._tickets.get(registration.ticket_type_id)
            if session is None or activity is None or ticket is None:
                continue
            views.append(
                RegistrationView(
                    registration=registration,
                    session=session,
                    activity=activity,
                    ticket=ticket,
                )
            )
        return views

    def _ensure_cooldown_passed(self, user: User, session_id: int, now) -> None:
        last = self._registrations.find_last_cancelled(user.user_id, session_id)  # type: ignore[arg-type]
        if (
            last is not None
            and last.cancelled_at is not None
            and now - last.cancelled_at < CANCEL_COOLDOWN
        ):
            raise RuleViolation("取消报名后 24 小时内不能再次报名该场次")
