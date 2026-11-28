"""领域异常。

异常只表达"业务规则不允许"，不承担提示文案的排版；
界面层负责把它们翻译成用户可读的提示。
"""

from __future__ import annotations

from datetime import datetime


class DomainError(Exception):
    """领域规则被违反的基类。"""


class InvalidTransition(DomainError):
    """当前状态不允许执行该操作。"""

    def __init__(self, entity: str, current: object, action: str) -> None:
        super().__init__(f"{entity}当前状态为 {current}，不能执行「{action}」")
        self.entity = entity
        self.current = current
        self.action = action


class RuleViolation(DomainError):
    """一般性的业务规则冲突。"""


class QuotaExceeded(RuleViolation):
    """名额已满。"""

    def __init__(self) -> None:
        super().__init__("名额已满")


class DuplicateRegistration(RuleViolation):
    """同一用户在同一场次已有有效报名。"""

    def __init__(self) -> None:
        super().__init__("你已报名该场次")


class RegistrationClosed(RuleViolation):
    """未在报名开放时间内。"""

    def __init__(self) -> None:
        super().__init__("当前不在报名时间内")


class AlreadyCheckedIn(DomainError):
    """重复扫码：报名已经核销过。"""

    def __init__(self, checked_in_at: datetime | None) -> None:
        super().__init__("该报名已核销")
        self.checked_in_at = checked_in_at


class AuthenticationError(DomainError):
    """手机号或密码不正确。"""

    def __init__(self) -> None:
        super().__init__("手机号或密码不正确")


class AccountLocked(DomainError):
    """账号因多次登录失败被临时锁定。"""

    def __init__(self, until: datetime) -> None:
        super().__init__(f"账号已锁定，请于 {until:%H:%M} 后重试")
        self.until = until
