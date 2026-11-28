"""名单导出服务。"""

from __future__ import annotations

import csv
from pathlib import Path

from ticketing.domain.enums import RegistrationStatus
from ticketing.infrastructure.repositories import (
    ActivityRepository,
    RegistrationRepository,
    SessionRepository,
    TicketTypeRepository,
    UserRepository,
)

MAX_ROWS_PER_FILE = 5000

STATUS_LABELS = {
    RegistrationStatus.CONFIRMED: "已确认",
    RegistrationStatus.CHECKED_IN: "已核销",
    RegistrationStatus.CANCELLED: "已取消",
    RegistrationStatus.ABSENT: "缺席",
    RegistrationStatus.EXPIRED: "已失效",
}


class ExportService:
    """把场次报名名单导出为 CSV，超过 5000 行自动分批。"""

    def __init__(
        self,
        registrations: RegistrationRepository,
        sessions: SessionRepository,
        tickets: TicketTypeRepository,
        users: UserRepository,
        activities: ActivityRepository,
    ) -> None:
        self._registrations = registrations
        self._sessions = sessions
        self._tickets = tickets
        self._users = users
        self._activities = activities

    def export_session(self, session_id: int, directory: Path) -> list[Path]:
        """导出某场次名单，返回生成的文件路径。"""
        session = self._sessions.get(session_id)
        if session is None:
            raise ValueError("场次不存在")

        rows = []
        for registration in self._registrations.list_by_session(session_id):
            user = self._users.get(registration.user_id)
            ticket = self._tickets.get(registration.ticket_type_id)
            rows.append(
                [
                    user.name if user is not None else "未知用户",
                    user.phone if user is not None else "",
                    ticket.name if ticket is not None else "未知票种",
                    registration.created_at.strftime("%Y-%m-%d %H:%M:%S")
                    if registration.created_at
                    else "",
                    STATUS_LABELS.get(registration.status, registration.status.value),
                ]
            )

        activity = self._activities.get(session.activity_id)
        title = _safe_name(activity.title if activity is not None else f"场次{session_id}")
        stamp = session.start_time.strftime("%Y%m%d_%H%M")

        directory.mkdir(parents=True, exist_ok=True)
        paths = []
        batches = [
            rows[index : index + MAX_ROWS_PER_FILE]
            for index in range(0, len(rows), MAX_ROWS_PER_FILE)
        ] or [[]]
        for index, batch in enumerate(batches, start=1):
            path = directory / f"{title}_{stamp}_名单_{index}.csv"
            with path.open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.writer(handle)
                writer.writerow(["姓名", "手机号", "票种", "报名时间", "核销状态"])
                writer.writerows(batch)
            paths.append(path)
        return paths


def _safe_name(text: str) -> str:
    """去掉文件名中不允许的字符。"""
    return "".join("_" if char in r'\/:*?"<>|' else char for char in text).strip() or "名单"
