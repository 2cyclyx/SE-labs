"""统计服务。"""

from __future__ import annotations

from ticketing.application.dto import SessionSummary
from ticketing.domain.enums import RegistrationStatus, WaitlistStatus
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    RegistrationRepository,
    SessionRepository,
    WaitlistRepository,
)


class StatisticsService:
    """按活动与场次汇总报名、核销与候补转化。"""

    def __init__(
        self,
        activities: ActivityRepository,
        sessions: SessionRepository,
        registrations: RegistrationRepository,
        waitlists: WaitlistRepository,
    ) -> None:
        self._activities = activities
        self._sessions = sessions
        self._registrations = registrations
        self._waitlists = waitlists

    def session_summaries(self, activity_id: int) -> list[SessionSummary]:
        """某活动下每个场次的统计。"""
        summaries = []
        for session in self._sessions.list_by_activity(activity_id):
            session_id = session.session_id  # type: ignore[assignment]
            checked_in = self._registrations.count_by_status(
                session_id, RegistrationStatus.CHECKED_IN
            )
            confirmed = (
                self._registrations.count_by_status(session_id, RegistrationStatus.CONFIRMED)
                + checked_in
                + self._registrations.count_by_status(session_id, RegistrationStatus.ABSENT)
            )
            summaries.append(
                SessionSummary(
                    session=session,
                    confirmed=confirmed,
                    checked_in=checked_in,
                    absent=self._registrations.count_by_status(
                        session_id, RegistrationStatus.ABSENT
                    ),
                    promoted=self._waitlists.count_by_status(
                        session_id, WaitlistStatus.PROMOTED
                    ),
                    check_in_rate=checked_in / confirmed if confirmed else 0.0,
                )
            )
        return summaries

    def daily_trend(self, activity_id: int) -> list[tuple[str, int]]:
        """每日新增报名量。"""
        return self._registrations.daily_counts(activity_id)
