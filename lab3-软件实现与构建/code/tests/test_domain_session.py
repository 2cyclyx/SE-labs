"""场次与票种的单元测试。"""

from __future__ import annotations

from datetime import datetime

import pytest

from ticketing.domain.enums import SessionStatus, TicketStatus
from ticketing.domain.errors import QuotaExceeded, RuleViolation
from ticketing.domain.session import Session, TicketType

START = datetime(2026, 11, 15, 14, 0)
END = datetime(2026, 11, 15, 16, 0)
REG_OPEN = datetime(2026, 11, 1, 0, 0)
REG_CLOSE = datetime(2026, 11, 15, 12, 0)


def make_session() -> Session:
    return Session(
        activity_id=1,
        start_time=START,
        end_time=END,
        venue="逸夫楼报告厅",
        capacity=200,
        reg_start_time=REG_OPEN,
        reg_deadline=REG_CLOSE,
    )


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 10, 20), SessionStatus.NOT_STARTED),
        (datetime(2026, 11, 5), SessionStatus.REGISTERING),
        (datetime(2026, 11, 15, 13, 0), SessionStatus.REG_CLOSED),
        (datetime(2026, 11, 15, 15, 0), SessionStatus.ONGOING),
        (datetime(2026, 11, 15, 17, 0), SessionStatus.FINISHED),
    ],
)
def test_status_at(now, expected):
    assert make_session().status_at(now) is expected


def test_refresh_status_updates_and_reports_change():
    session = make_session()

    assert session.refresh_status(datetime(2026, 11, 5)) is True
    assert session.status is SessionStatus.REGISTERING
    assert session.refresh_status(datetime(2026, 11, 6)) is False


def test_cancelled_session_is_not_registerable():
    session = make_session()
    session.cancel()

    assert session.is_registerable(datetime(2026, 11, 5)) is False


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 10, 31, 23, 59), False),
        (datetime(2026, 11, 1, 0, 0), True),
        (datetime(2026, 11, 15, 11, 59), True),
        (datetime(2026, 11, 15, 12, 0), False),
    ],
)
def test_registration_window(now, expected):
    assert make_session().is_registerable(now) is expected


def test_ticket_remaining_never_negative():
    ticket = TicketType(session_id=1, name="普通票", quota=10)

    assert ticket.remaining(3) == 7
    assert ticket.remaining(12) == 0


def test_ticket_rejects_when_sold_out():
    ticket = TicketType(session_id=1, name="普通票", quota=10)

    with pytest.raises(QuotaExceeded):
        ticket.ensure_sellable(0)


def test_ticket_rejects_when_not_on_sale():
    ticket = TicketType(
        session_id=1,
        name="学生票",
        quota=10,
        status=TicketStatus.SUSPENDED,
    )

    with pytest.raises(RuleViolation):
        ticket.ensure_sellable(5)
