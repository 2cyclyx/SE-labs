"""定时任务服务：状态推进、缺席标记、候补超时与活动结束。"""

from __future__ import annotations

from dataclasses import dataclass

from ticketing.clock import Clock
from ticketing.domain.enums import ActivityStatus, SessionStatus
from ticketing.infrastructure.database import Database
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    RegistrationRepository,
    SessionRepository,
)


@dataclass
class TickReport:
    """一次调度执行的结果，便于界面展示与日志记录。"""

    refreshed_sessions: int = 0
    marked_absent: int = 0
    expired_waitlists: int = 0
    finished_activities: int = 0


class SchedulerService:
    """由界面定时器驱动，负责没有用户操作也会发生的变化。"""

    def __init__(
        self,
        *,
        database: Database,
        activities: ActivityRepository,
        sessions: SessionRepository,
        registrations: RegistrationRepository,
        waitlists,
        clock: Clock,
    ) -> None:
        self._database = database
        self._activities = activities
        self._sessions = sessions
        self._registrations = registrations
        self._waitlists = waitlists
        self._clock = clock

    def tick(self) -> TickReport:
        """推进一轮状态。可被界面定时器反复调用。"""
        report = TickReport()
        now = self._clock.now()
        with self._database.transaction():
            for session in self._sessions.list_unfinished():
                if session.refresh_status(now):
                    self._sessions.update(session)
                    report.refreshed_sessions += 1
                if session.status is SessionStatus.FINISHED:
                    report.marked_absent += self._mark_absent(session.session_id)  # type: ignore[arg-type]

            report.expired_waitlists = self._waitlists.expire_timeouts()
            report.finished_activities = self._finish_completed_activities()
        return report

    def _mark_absent(self, session_id: int) -> int:
        registrations = self._registrations.list_confirmed(session_id)
        for registration in registrations:
            registration.mark_absent()
            self._registrations.update(registration)
        return len(registrations)

    def _finish_completed_activities(self) -> int:
        finished = 0
        for activity in self._activities.list_by_status(ActivityStatus.PUBLISHED):
            sessions = self._sessions.list_by_activity(activity.activity_id)  # type: ignore[arg-type]
            if sessions and all(
                item.status is SessionStatus.FINISHED for item in sessions
            ):
                activity.finish()
                activity.updated_at = self._clock.now()
                self._activities.update(activity)
                finished += 1
        return finished
