"""用户与登录锁定策略的单元测试。"""

from __future__ import annotations

from datetime import datetime, timedelta

from ticketing.domain.enums import Role
from ticketing.domain.user import LOCK_DURATION, MAX_LOGIN_FAILURES, User

NOW = datetime(2026, 11, 15, 14, 0)


def make_user() -> User:
    return User(phone="13800138000", password_hash="hash", name="刘浩然", role=Role.PARTICIPANT)


def test_user_is_not_locked_initially():
    assert make_user().is_locked(NOW) is False


def test_account_locks_after_max_failures():
    user = make_user()
    for _ in range(MAX_LOGIN_FAILURES - 1):
        user.record_login_failure(NOW)

    assert user.is_locked(NOW) is False

    user.record_login_failure(NOW)

    assert user.is_locked(NOW) is True
    assert user.is_locked(NOW + LOCK_DURATION - timedelta(seconds=1)) is True
    assert user.is_locked(NOW + LOCK_DURATION) is False


def test_successful_login_resets_failures():
    user = make_user()
    user.record_login_failure(NOW)
    user.record_login_failure(NOW)

    user.reset_login_failures()

    assert user.fail_count == 0
    assert user.locked_until is None


def test_only_organizer_role_is_organizer():
    user = make_user()
    assert user.is_organizer() is False

    user.role = Role.ORGANIZER
    assert user.is_organizer() is True
