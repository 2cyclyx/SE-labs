"""候补服务：排队、递补通知与超时处理。"""

from __future__ import annotations

from datetime import timedelta

from ticketing.application.dto import WaitlistView
from ticketing.clock import Clock
from ticketing.domain.enums import (
    NotificationType,
    RegistrationStatus,
    WaitlistStatus,
)
from ticketing.domain.errors import (
    DuplicateRegistration,
    InvalidTransition,
    RegistrationClosed,
    RuleViolation,
)
from ticketing.domain.registration import Registration, WaitlistEntry
from ticketing.domain.user import User
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    RegistrationRepository,
    SessionRepository,
    TicketTypeRepository,
    WaitlistRepository,
)

CONFIRM_WINDOW = timedelta(hours=1)


class WaitlistService:
    """候补队列。递补采用"先通知、后确认"，确认才真正占名额。"""

    def __init__(
        self,
        *,
        database: Database,
        waitlists: WaitlistRepository,
        registrations: RegistrationRepository,
        sessions: SessionRepository,
        tickets: TicketTypeRepository,
        activities: ActivityRepository,
        notifications,
        audit,
        clock: Clock,
    ) -> None:
        self._database = database
        self._waitlists = waitlists
        self._registrations = registrations
        self._sessions = sessions
        self._tickets = tickets
        self._activities = activities
        self._notifications = notifications
        self._audit = audit
        self._clock = clock

    def enqueue(self, user: User, session_id: int, ticket_type_id: int) -> WaitlistEntry:
        """名额已满时加入候补队列。"""
        with self._database.transaction():
            session = self._sessions.get(session_id)
            if session is None:
                raise RuleViolation("场次不存在")
            now = self._clock.now()
            if not session.is_registerable(now):
                raise RegistrationClosed()
            if self._registrations.find_active(user.user_id, session_id) is not None:
                raise DuplicateRegistration()
            if self._waitlists.find_waiting(user.user_id, session_id) is not None:
                raise RuleViolation("你已在候补队列中")

            ticket = self._tickets.get(ticket_type_id)
            if ticket is None or ticket.session_id != session_id:
                raise RuleViolation("票种不属于该场次")
            sold = self._registrations.count_active_for_ticket(ticket_type_id)
            if ticket.remaining(sold) > 0:
                raise RuleViolation("该票种仍有名额，请直接报名")

            entry = WaitlistEntry(
                user_id=user.user_id,  # type: ignore[arg-type]
                session_id=session_id,
                ticket_type_id=ticket_type_id,
                queue_no=self._waitlists.next_queue_no(session_id),
                created_at=now,
            )
            self._waitlists.add(entry)
            self._audit.record(user.user_id, "JOIN_WAITLIST", "WAITLIST", entry.wait_id)
        return entry

    def notify_head(self, session_id: int, ticket_type_id: int | None = None) -> None:
        """名额释放后通知队首。已通知过的候补不重复通知；给出票种时只看该票种。"""
        entry = self._waitlists.head_waiting(session_id, ticket_type_id)
        if entry is None or entry.confirm_deadline is not None:
            return
        now = self._clock.now()
        with self._database.transaction():
            entry.notify(now, now + CONFIRM_WINDOW)
            self._waitlists.update(entry)
            self._notifications.notify(
                entry.user_id, NotificationType.WAITLIST_PROMOTED, entry.wait_id
            )

    def confirm(self, user: User, wait_id: int) -> Registration:
        """候补者确认递补，生成正式报名。"""
        with self._database.transaction():
            entry = self._waitlists.get(wait_id)
            if entry is None or entry.user_id != user.user_id:
                raise RuleViolation("候补记录不存在")
            if entry.status is not WaitlistStatus.WAITING:
                raise InvalidTransition("候补记录", entry.status, "确认递补")
            if entry.confirm_deadline is None:
                raise RuleViolation("尚未收到递补通知")
            now = self._clock.now()
            if now >= entry.confirm_deadline:
                raise RuleViolation("确认已超时，名额已顺延")

            ticket = self._tickets.get(entry.ticket_type_id)
            if ticket is None:
                raise RuleViolation("票种不存在")
            sold = self._registrations.count_active_for_ticket(entry.ticket_type_id)
            ticket.ensure_sellable(ticket.remaining(sold))

            registration = Registration(
                user_id=user.user_id,  # type: ignore[arg-type]
                session_id=entry.session_id,
                ticket_type_id=entry.ticket_type_id,
                request_no=f"wait-{wait_id}",
                status=RegistrationStatus.CONFIRMED,
                created_at=now,
            )
            self._registrations.add(registration)
            entry.promote()
            self._waitlists.update(entry)
            self._notifications.notify(
                user.user_id, NotificationType.REGISTER_SUCCESS, registration.reg_id
            )
            self._audit.record(user.user_id, "PROMOTE_WAITLIST", "WAITLIST", wait_id)
        return registration

    def cancel(self, user: User, wait_id: int) -> None:
        """主动放弃候补。"""
        with self._database.transaction():
            entry = self._waitlists.get(wait_id)
            if entry is None or entry.user_id != user.user_id:
                raise RuleViolation("候补记录不存在")
            entry.cancel()
            self._waitlists.update(entry)
            self._audit.record(user.user_id, "CANCEL_WAITLIST", "WAITLIST", wait_id)

    def expire_timeouts(self) -> int:
        """把超时未确认的候补置为失效，并顺延通知下一位。"""
        now = self._clock.now()
        overdue = self._waitlists.list_overdue(
            now.isoformat(sep=" ", timespec="seconds")
        )
        for entry in overdue:
            with self._database.transaction():
                entry.expire()
                self._waitlists.update(entry)
                self._audit.record(None, "EXPIRE_WAITLIST", "WAITLIST", entry.wait_id)
            self.notify_head(entry.session_id, entry.ticket_type_id)
        return len(overdue)

    def my_entry(self, user: User, session_id: int) -> WaitlistEntry | None:
        """当前用户在某场次的候补记录，没有则返回 None。"""
        return self._waitlists.find_waiting(user.user_id, session_id)  # type: ignore[arg-type]

    def my_waitlist(self, user: User) -> list[WaitlistView]:
        """我的候补记录及当前排位。"""
        views = []
        for entry in self._waitlists.list_by_user(user.user_id):  # type: ignore[attr-defined]
            if entry.status is not WaitlistStatus.WAITING:
                continue
            session = self._sessions.get(entry.session_id)
            activity = self._activities.get(session.activity_id) if session else None
            ticket = self._tickets.get(entry.ticket_type_id)
            if session is None or activity is None or ticket is None:
                continue
            position = 1 + sum(
                1
                for other in self._waitlists.list_waiting(entry.session_id)
                if other.queue_no < entry.queue_no
            )
            views.append(
                WaitlistView(
                    entry=entry,
                    session=session,
                    activity=activity,
                    ticket=ticket,
                    position=position,
                )
            )
        return views
