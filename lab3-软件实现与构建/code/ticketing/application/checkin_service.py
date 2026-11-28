"""现场核销服务。"""

from __future__ import annotations

from ticketing.application.dto import CheckInResult, RosterEntry, SessionOption
from ticketing.clock import Clock
from ticketing.domain.errors import AlreadyCheckedIn, RuleViolation
from ticketing.domain.user import User
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    RegistrationRepository,
    SessionRepository,
    TicketTypeRepository,
    UserRepository,
    VerifierRepository,
)

CODE_PREFIX = "MAOTUAN"


def make_checkin_code(reg_id: int, request_no: str) -> str:
    """生成签到码。request_no 由客户端随机生成，保证不可猜。"""
    return f"{CODE_PREFIX}:{reg_id}:{request_no}"


def parse_checkin_code(code: str) -> tuple[int, str]:
    """解析签到码，返回报名编号与请求号。"""
    parts = code.strip().split(":")
    if len(parts) != 3 or parts[0] != CODE_PREFIX:
        raise RuleViolation("签到码格式不正确")
    try:
        return int(parts[1]), parts[2]
    except ValueError as exc:
        raise RuleViolation("签到码格式不正确") from exc


class CheckInService:
    """核销与现场名单。"""

    def __init__(
        self,
        *,
        database: Database,
        registrations: RegistrationRepository,
        activities: ActivityRepository,
        sessions: SessionRepository,
        tickets: TicketTypeRepository,
        users: UserRepository,
        verifiers: VerifierRepository,
        audit,
        clock: Clock,
    ) -> None:
        self._database = database
        self._registrations = registrations
        self._activities = activities
        self._sessions = sessions
        self._tickets = tickets
        self._users = users
        self._verifiers = verifiers
        self._audit = audit
        self._clock = clock

    def check_in(self, verifier: User, session_id: int, code: str) -> CheckInResult:
        """核销签到码。重复扫码返回首次核销时间，不重复计数。"""
        with self._database.transaction():
            self._require_valid_verifier(verifier, session_id)
            reg_id, request_no = parse_checkin_code(code)
            registration = self._registrations.get(reg_id)
            if registration is None or registration.request_no != request_no:
                raise RuleViolation("签到码无效")
            if registration.session_id != session_id:
                raise RuleViolation("不是本场次的签到码")

            user = self._users.get(registration.user_id)
            ticket = self._tickets.get(registration.ticket_type_id)
            user_name = user.name if user is not None else "未知用户"
            ticket_name = ticket.name if ticket is not None else "未知票种"

            try:
                registration.check_in(verifier.user_id, self._clock.now())  # type: ignore[arg-type]
            except AlreadyCheckedIn as error:
                return CheckInResult(user_name, ticket_name, error.checked_in_at, True)

            self._registrations.update(registration)
            self._audit.record(verifier.user_id, "CHECK_IN", "REGISTRATION", reg_id)
            return CheckInResult(
                user_name, ticket_name, registration.checked_in_at, False
            )

    def session_roster(self, verifier: User, session_id: int) -> list[RosterEntry]:
        """本场次名单，供检票人员核对。"""
        self._require_valid_verifier(verifier, session_id)
        entries = []
        for registration in self._registrations.list_by_session(session_id):
            user = self._users.get(registration.user_id)
            ticket = self._tickets.get(registration.ticket_type_id)
            entries.append(
                RosterEntry(
                    user_name=user.name if user is not None else "未知用户",
                    phone=user.phone if user is not None else "",
                    ticket_name=ticket.name if ticket is not None else "未知票种",
                    status=registration.status,
                    checked_in_at=registration.checked_in_at,
                )
            )
        return entries

    def authorized_sessions(self, verifier: User) -> list[SessionOption]:
        """当前检票人员仍有效的授权场次，附带活动名称。"""
        now = self._clock.now()
        options = []
        for record in self._verifiers.list_by_user(verifier.user_id):  # type: ignore[arg-type]
            session = self._sessions.get(record.session_id)
            if session is None or not record.is_valid(now):
                continue
            activity = self._activities.get(session.activity_id)
            if activity is not None:
                options.append(SessionOption(session=session, activity=activity))
        return options

    def _require_valid_verifier(self, verifier: User, session_id: int) -> None:
        record = self._verifiers.find(verifier.user_id, session_id)  # type: ignore[arg-type]
        if record is None or not record.is_valid(self._clock.now()):
            raise RuleViolation("你没有被授权核销该场次")
