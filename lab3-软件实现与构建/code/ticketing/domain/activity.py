"""活动实体与状态转换。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ticketing.domain.enums import ActivityStatus
from ticketing.domain.errors import InvalidTransition

# 展示性内容，修改后无需重新审核
CONTENT_FIELDS = ("title", "description", "cover")


@dataclass
class Activity:
    """一场活动，下辖若干场次。"""

    org_id: int
    title: str
    owner_id: int
    description: str = ""
    cover: str = ""
    status: ActivityStatus = ActivityStatus.DRAFT
    reject_reason: str = ""
    activity_id: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def submit_audit(self) -> None:
        """提交审核：草稿或已发布（修改后）都可以进入待审核。"""
        self.reject_reason = ""
        self._transition(
            ActivityStatus.PENDING,
            "提交审核",
            {ActivityStatus.DRAFT, ActivityStatus.PUBLISHED},
        )

    def approve(self) -> None:
        """管理员审核通过。"""
        self._transition(ActivityStatus.PUBLISHED, "审核通过", {ActivityStatus.PENDING})

    def reject(self, reason: str = "") -> None:
        """管理员驳回，回到草稿并保留驳回原因。"""
        self._transition(ActivityStatus.DRAFT, "驳回", {ActivityStatus.PENDING})
        self.reject_reason = reason

    def finish(self) -> None:
        """全部场次结束后自动结束。"""
        self._transition(ActivityStatus.FINISHED, "结束活动", {ActivityStatus.PUBLISHED})

    def cancel(self) -> None:
        """管理员取消活动，已发布的活动才可取消。"""
        self._transition(ActivityStatus.CANCELLED, "取消活动", {ActivityStatus.PUBLISHED})

    def can_edit_freely(self) -> bool:
        """已发布活动的展示性内容可直接改，关键信息要走审核。"""
        return self.status is ActivityStatus.PUBLISHED

    def _transition(
        self,
        target: ActivityStatus,
        action: str,
        allowed: set[ActivityStatus],
    ) -> None:
        if self.status not in allowed:
            raise InvalidTransition("活动", self.status, action)
        self.status = target
