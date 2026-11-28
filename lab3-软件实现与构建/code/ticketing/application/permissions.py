"""角色校验。

把"谁可以做什么"集中在一个地方，服务方法开头调用，
避免权限判断散落在各处的 if 里。
"""

from __future__ import annotations

from ticketing.domain.enums import Role
from ticketing.domain.errors import RuleViolation
from ticketing.domain.user import User

ROLE_LABELS = {
    Role.PARTICIPANT: "参与者",
    Role.ORGANIZER: "组织者",
    Role.VERIFIER: "检票人员",
    Role.ADMIN: "平台管理员",
}


def require_role(user: User, role: Role, action: str) -> None:
    """要求当前用户具备指定角色。"""
    if user.role is not role:
        raise RuleViolation(f"「{action}」仅限{ROLE_LABELS[role]}")


def require_organizer_with_org(user: User, action: str) -> None:
    """组织者必须归属某个机构才能发布活动。"""
    require_role(user, Role.ORGANIZER, action)
    if user.org_id is None:
        raise RuleViolation("当前组织者未绑定机构")
