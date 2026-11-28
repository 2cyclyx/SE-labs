"""检票授权服务：组织者按场次邀请检票人员，检票人员自行设置口令。"""

from __future__ import annotations

import secrets

from ticketing.application.permissions import require_organizer_with_org
from ticketing.clock import Clock
from ticketing.domain.enums import Role, VerifierStatus
from ticketing.domain.errors import RuleViolation
from ticketing.domain.session import Session
from ticketing.domain.support import SessionVerifier
from ticketing.domain.user import User
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    SessionRepository,
    UserRepository,
    VerifierRepository,
)
from ticketing.security import hash_password

UNUSABLE_PASSWORD = "!"


class VerifierService:
    """检票授权的邀请与激活。"""

    def __init__(  # pylint: disable=too-many-arguments
        self,
        *,
        database: Database,
        users: UserRepository,
        verifiers: VerifierRepository,
        sessions: SessionRepository,
        activities: ActivityRepository,
        clock: Clock,
    ) -> None:
        self._database = database
        self._users = users
        self._verifiers = verifiers
        self._sessions = sessions
        self._activities = activities
        self._clock = clock

    def invite(self, organizer: User, session_id: int, name: str, phone: str) -> SessionVerifier:
        """邀请检票人员；首次邀请会创建待激活的账号。"""
        require_organizer_with_org(organizer, "邀请检票人员")
        session = self._owned_session(organizer, session_id)
        with self._database.transaction():
            user = self._users.get_by_phone(phone)
            if user is None:
                user = User(
                    phone=phone,
                    password_hash=UNUSABLE_PASSWORD,
                    name=name,
                    role=Role.VERIFIER,
                    status="INVITED",
                )
                self._users.add(user)
            elif user.role is not Role.VERIFIER:
                raise RuleViolation("该手机号已被其他角色占用")

            existing = self._verifiers.find(user.user_id, session_id)  # type: ignore[arg-type]
            if existing is not None and existing.status is not VerifierStatus.EXPIRED:
                raise RuleViolation("该场次已邀请过此检票人员")

            record = SessionVerifier(
                user_id=user.user_id,  # type: ignore[arg-type]
                session_id=session_id,
                invite_token=secrets.token_hex(8),
                expire_at=session.end_time,
            )
            self._verifiers.add(record)
        return record

    def accept(self, token: str, password: str) -> User:
        """检票人员凭邀请令牌设置口令，授权随即生效。"""
        record = self._verifiers.find_by_token(token)
        if record is None:
            raise RuleViolation("邀请令牌无效")
        if record.status is not VerifierStatus.INVITED:
            raise RuleViolation("该邀请已使用或已失效")
        user = self._users.get(record.user_id)
        if user is None:
            raise RuleViolation("邀请对应的账号不存在")

        with self._database.transaction():
            user.password_hash = hash_password(password)
            user.status = "ACTIVE"
            self._users.update(user)
            record.accept()
            self._verifiers.update(record)
        return user

    def list_for_session(self, organizer: User, session_id: int) -> list[SessionVerifier]:
        """某场次已邀请的检票人员。"""
        self._owned_session(organizer, session_id)
        return self._verifiers.list_by_session(session_id)

    def _owned_session(self, organizer: User, session_id: int) -> Session:
        session = self._sessions.get(session_id)
        if session is None:
            raise RuleViolation("场次不存在")
        activity = self._activities.get(session.activity_id)
        if activity is None or activity.owner_id != organizer.user_id:
            raise RuleViolation("无权操作其他组织者的场次")
        return session
