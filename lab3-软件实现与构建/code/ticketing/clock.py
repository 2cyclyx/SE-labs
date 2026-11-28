"""时钟抽象。

业务代码不直接调用 ``datetime.now``，而是通过 ``Clock`` 取时间，
测试时注入 ``FrozenClock`` 就能精确控制报名截止、候补超时等场景。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    """时间来源。"""

    def now(self) -> datetime:
        """当前时间。"""


class SystemClock:
    """系统时钟。"""

    def now(self) -> datetime:
        return datetime.now()


class FrozenClock:
    """测试用时钟，可手动推进。"""

    def __init__(self, moment: datetime) -> None:
        self._moment = moment

    def now(self) -> datetime:
        return self._moment

    def advance(self, delta: timedelta) -> None:
        """向前推进时间。"""
        self._moment += delta
