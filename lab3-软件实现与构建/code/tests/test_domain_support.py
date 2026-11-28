"""检票授权、通知与日志的单元测试。"""

from __future__ import annotations

from datetime import datetime

import pytest

from ticketing.domain.enums import (
    NotificationChannel,
    NotificationStatus,
    NotificationType,
    VerifierStatus,
)
from ticketing.domain.errors import InvalidTransition
from ticketing.domain.support import Notification, OperationLog, SessionVerifier

NOW = datetime(2026, 11, 15, 14, 0)


def test_verifier_becomes_valid_after_accepting():
    verifier = SessionVerifier(
        user_id=1,
        session_id=2,
        invite_token="token",
        expire_at=datetime(2026, 11, 16, 0, 0),
    )
    assert verifier.is_valid(NOW) is False

    verifier.accept()

    assert verifier.status is VerifierStatus.ACTIVE
    assert verifier.is_valid(NOW) is True


def test_verifier_expires_after_session():
    verifier = SessionVerifier(
        user_id=1,
        session_id=2,
        invite_token="token",
        expire_at=datetime(2026, 11, 16, 0, 0),
    )
    verifier.accept()

    assert verifier.is_valid(datetime(2026, 11, 16, 1, 0)) is False


def test_verifier_cannot_accept_twice():
    verifier = SessionVerifier(
        user_id=1,
        session_id=2,
        invite_token="token",
        expire_at=datetime(2026, 11, 16, 0, 0),
    )
    verifier.accept()

    with pytest.raises(InvalidTransition):
        verifier.accept()


def test_notification_marks_sent_and_failed():
    sent = Notification(user_id=1, type=NotificationType.REGISTER_SUCCESS)
    sent.mark_sent(NOW)
    assert sent.status is NotificationStatus.SENT
    assert sent.sent_at == NOW

    failed = Notification(
        user_id=1,
        type=NotificationType.REGISTER_SUCCESS,
        channel=NotificationChannel.EMAIL,
    )
    failed.mark_failed()
    assert failed.status is NotificationStatus.FAILED


def test_operation_log_defaults_to_success():
    log = OperationLog(action="AUDIT_ACTIVITY", target_type="ACTIVITY", target_id=1)

    assert log.result == "SUCCESS"
    assert log.operator_id is None
