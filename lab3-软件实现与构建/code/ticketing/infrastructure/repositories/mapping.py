"""时间字段的存取转换。"""

from __future__ import annotations

from datetime import datetime


def to_text(value: datetime | None) -> str | None:
    """datetime → 数据库文本。"""
    if value is None:
        return None
    return value.isoformat(sep=" ", timespec="seconds")


def to_datetime(value: str | None) -> datetime | None:
    """数据库文本 → datetime。"""
    if value is None:
        return None
    return datetime.fromisoformat(value)
