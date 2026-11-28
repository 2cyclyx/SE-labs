"""活动状态转换的单元测试。"""

from __future__ import annotations

import pytest

from ticketing.domain.activity import Activity
from ticketing.domain.enums import ActivityStatus
from ticketing.domain.errors import InvalidTransition


def make_activity() -> Activity:
    return Activity(org_id=1, title="人工智能前沿讲坛", owner_id=2)


def test_new_activity_is_draft():
    assert make_activity().status is ActivityStatus.DRAFT


def test_submit_then_approve():
    activity = make_activity()
    activity.submit_audit()
    assert activity.status is ActivityStatus.PENDING

    activity.approve()
    assert activity.status is ActivityStatus.PUBLISHED


def test_reject_returns_to_draft():
    activity = make_activity()
    activity.submit_audit()
    activity.reject()

    assert activity.status is ActivityStatus.DRAFT


def test_published_activity_can_be_resubmitted_after_edit():
    activity = make_activity()
    activity.submit_audit()
    activity.approve()

    activity.submit_audit()

    assert activity.status is ActivityStatus.PENDING


def test_published_activity_can_finish_or_cancel():
    finished = make_activity()
    finished.submit_audit()
    finished.approve()
    finished.finish()
    assert finished.status is ActivityStatus.FINISHED

    cancelled = make_activity()
    cancelled.submit_audit()
    cancelled.approve()
    cancelled.cancel()
    assert cancelled.status is ActivityStatus.CANCELLED


def _draft() -> Activity:
    return make_activity()


def _pending() -> Activity:
    activity = make_activity()
    activity.submit_audit()
    return activity


def _published() -> Activity:
    activity = _pending()
    activity.approve()
    return activity


def _finished() -> Activity:
    activity = _published()
    activity.finish()
    return activity


def _cancelled() -> Activity:
    activity = _published()
    activity.cancel()
    return activity


@pytest.mark.parametrize(
    ("prepare", "action"),
    [
        (_draft, "approve"),
        (_draft, "reject"),
        (_draft, "finish"),
        (_draft, "cancel"),
        (_pending, "finish"),
        (_pending, "cancel"),
        (_published, "approve"),
        (_published, "reject"),
        (_finished, "submit_audit"),
        (_finished, "cancel"),
        (_cancelled, "submit_audit"),
        (_cancelled, "cancel"),
    ],
)
def test_forbidden_transitions_raise(prepare, action):
    activity = prepare()

    with pytest.raises(InvalidTransition):
        getattr(activity, action)()
