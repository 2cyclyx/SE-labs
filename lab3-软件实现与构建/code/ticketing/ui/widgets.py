"""界面通用工具。"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)


def money(cents: int) -> str:
    """把“分”格式化为人民币文本。"""
    if cents <= 0:
        return "免费"
    return f"¥{cents / 100:.0f}" if cents % 100 == 0 else f"¥{cents / 100:.2f}"


def fmt_time(value: datetime | None) -> str:
    """时间显示为分钟精度。"""
    if value is None:
        return "—"
    return value.strftime("%Y-%m-%d %H:%M")


def make_table(headers: list[str]) -> QTableWidget:
    """创建只读、整行选择的表格。"""
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return table


def fill_table(table: QTableWidget, rows: list[list[str]]) -> None:
    """整体替换表格内容。"""
    table.setRowCount(len(rows))
    for row_index, row in enumerate(rows):
        for column, text in enumerate(row):
            item = QTableWidgetItem(text)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            table.setItem(row_index, column, item)


def selected_index(table: QTableWidget) -> int | None:
    """当前选中行号，未选中时返回 None。"""
    rows = table.selectionModel().selectedRows() if table.selectionModel() else []
    return rows[0].row() if rows else None


def show_error(parent: QWidget, message: str) -> None:
    """错误提示。"""
    QMessageBox.warning(parent, "操作未完成", message)


def show_info(parent: QWidget, message: str) -> None:
    """一般提示。"""
    QMessageBox.information(parent, "提示", message)


def confirm(parent: QWidget, message: str) -> bool:
    """二次确认。"""
    answer = QMessageBox.question(
        parent,
        "请确认",
        message,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
    )
    return answer is QMessageBox.StandardButton.Yes


ACTIVITY_STATUS_LABELS = {
    "DRAFT": "草稿",
    "PENDING": "待审核",
    "PUBLISHED": "已发布",
    "FINISHED": "已结束",
    "CANCELLED": "已取消",
}

REGISTRATION_STATUS_LABELS = {
    "CONFIRMED": "已确认",
    "CHECKED_IN": "已核销",
    "CANCELLED": "已取消",
    "ABSENT": "缺席",
    "EXPIRED": "已失效",
}

SESSION_STATUS_LABELS = {
    "NOT_STARTED": "未开始",
    "REGISTERING": "报名中",
    "REG_CLOSED": "报名截止",
    "ONGOING": "进行中",
    "FINISHED": "已结束",
    "CANCELLED": "已取消",
}

ROLE_LABELS = {
    "PARTICIPANT": "参与者",
    "ORGANIZER": "组织者",
    "VERIFIER": "检票人员",
    "ADMIN": "平台管理员",
}


def status_label(mapping: dict[str, str], value) -> str:
    """把枚举值翻译为中文。"""
    key = getattr(value, "value", value)
    return mapping.get(key, str(key))

VERIFIER_STATUS_LABELS = {
    "INVITED": "待激活",
    "ACTIVE": "已激活",
    "EXPIRED": "已失效",
}
