"""报名与候补的单元测试。"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from ticketing.domain.enums import RegistrationStatus, WaitlistStatus
from ticketing.domain.errors import AlreadyCheckedIn, InvalidTransition
from ticketing.domain.registration import Registration, WaitlistEntry

NOW = datetime(2026, 11, 15, 14, 0)


def make_registration() -> Registration:
    return Registration(
        user_id=1,
        session_id=2,
        ticket_type_id=3,
        request_no="req-001",
        created_at=NOW,
    )


def test_new_registration_is_active():
    registration = make_registration()

    assert registration.status is RegistrationStatus.CONFIRMED
    assert registration.is_active is True


def test_cancel_frees_the_seat():
    registration = make_registration()
    registration.cancel(NOW)

    assert registration.status is RegistrationStatus.CANCELLED
    assert registration.is_active is False


def test_cancel_twice_is_rejected():
    registration = make_registration()
    registration.cancel(NOW)

    with pytest.raises(InvalidTransition):
        registration.cancel(NOW)


def test_check_in_records_operator_and_time():
    registration = make_registration()
    registration.check_in(operator_id=9, now=NOW)

    assert registration.status is RegistrationStatus.CHECKED_IN
    assert registration.checked_in_at == NOW
    assert registration.checked_in_by == 9


def test_repeated_check_in_reports_first_time():
    registration = make_registration()
    registration.check_in(operator_id=9, now=NOW)

    with pytest.raises(AlreadyCheckedIn) as error:
        registration.check_in(operator_id=9, now=NOW + timedelta(minutes=1))

    assert error.value.checked_in_at == NOW


def test_check_in_rejects_cancelled_registration():
    registration = make_registration()
    registration.cancel(NOW)

    with pytest.raises(InvalidTransition):
        registration.check_in(operator_id=9, now=NOW)


def test_absent_and_expired_are_terminal():
    absent = make_registration()
    absent.mark_absent()
    assert absent.status is RegistrationStatus.ABSENT

    expired = make_registration()
    expired.invalidate()
    assert expired.status is RegistrationStatus.EXPIRED


def test_waitlist_notify_sets_deadline():
    entry = WaitlistEntry(
        user_id=1, session_id=2, ticket_type_id=3, queue_no=1, created_at=NOW
    )

    entry.notify(now=NOW, deadline=NOW + timedelta(hours=1))

    assert entry.notified_at == NOW
    assert entry.confirm_deadline == NOW + timedelta(hours=1)


def test_waitlist_confirmation_expires_after_deadline():
    entry = WaitlistEntry(
        user_id=1, session_id=2, ticket_type_id=3, queue_no=1, created_at=NOW
    )
    entry.notify(now=NOW, deadline=NOW + timedelta(hours=1))

    assert entry.is_confirmation_expired(NOW + timedelta(minutes=59)) is False
    assert entry.is_confirmation_expired(NOW + timedelta(hours=1)) is True


def test_waitlist_promote_and_cancel():
    promoted = WaitlistEntry(user_id=1, session_id=2, ticket_type_id=3, queue_no=1)
    promoted.promote()
    assert promoted.status is WaitlistStatus.PROMOTED

    with pytest.raises(InvalidTransition):
        promoted.cancel()

    cancelled = WaitlistEntry(user_id=1, session_id=2, ticket_type_id=3, queue_no=2)
    cancelled.cancel()
    assert cancelled.status is WaitlistStatus.CANCELLED
