"""账号与登录服务。"""

from __future__ import annotations

from ticketing.application.permissions import require_role
from ticketing.clock import Clock
from ticketing.domain.enums import Role
from ticketing.domain.errors import AccountLocked, AuthenticationError, RuleViolation
from ticketing.domain.user import Organization, User
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import OrganizationRepository, UserRepository
from ticketing.security import hash_password, verify_password


class AuthService:
    """注册、登录与机构账号开通。"""

    def __init__(
        self,
        database: Database,
        users: UserRepository,
        organizations: OrganizationRepository,
        clock: Clock,
    ) -> None:
        self._database = database
        self._users = users
        self._organizations = organizations
        self._clock = clock

    def register_participant(self, phone: str, password: str, name: str) -> User:
        """自助注册，注册出来的账号一律是参与者。"""
        with self._database.transaction():
            self._ensure_phone_available(phone)
            user = User(
                phone=phone,
                password_hash=hash_password(password),
                name=name,
                role=Role.PARTICIPANT,
            )
            self._users.add(user)
        return user

    def create_organizer(
        self,
        admin: User,
        *,
        org_name: str,
        qualification: str,
        phone: str,
        password: str,
        name: str,
    ) -> User:
        """管理员审核机构资质后开通组织者账号。"""
        require_role(admin, Role.ADMIN, "开通机构账号")
        with self._database.transaction():
            self._ensure_phone_available(phone)
            organization = Organization(name=org_name, qualification=qualification)
            self._organizations.add(organization)
            user = User(
                phone=phone,
                password_hash=hash_password(password),
                name=name,
                role=Role.ORGANIZER,
                org_id=organization.org_id,
            )
            self._users.add(user)
        return user

    def login(self, phone: str, password: str) -> User:
        """校验口令，处理锁定与失败计数。"""
        user = self._users.get_by_phone(phone)
        now = self._clock.now()
        if user is None:
            raise AuthenticationError()
        if user.is_locked(now):
            raise AccountLocked(user.locked_until)  # type: ignore[arg-type]

        if not verify_password(password, user.password_hash):
            with self._database.transaction():
                user.record_login_failure(now)
                self._users.update(user)
            raise AuthenticationError()

        if user.fail_count or user.locked_until is not None:
            with self._database.transaction():
                user.reset_login_failures()
                self._users.update(user)
        return user

    def get_user(self, user_id: int) -> User | None:
        """按编号取用户，供界面补充展示信息。"""
        return self._users.get(user_id)

    def _ensure_phone_available(self, phone: str) -> None:
        if self._users.get_by_phone(phone) is not None:
            raise RuleViolation("该手机号已注册")
