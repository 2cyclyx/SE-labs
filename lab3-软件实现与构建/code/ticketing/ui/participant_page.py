"""参与者：活动列表。"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ticketing.application.dto import ActivityDetail
from ticketing.context import AppContext
from ticketing.domain.user import User
from ticketing.ui.activity_dialog import ActivityDialog
from ticketing.ui.widgets import (
    fmt_time,
    fill_table,
    make_table,
    selected_index,
    status_label,
    SESSION_STATUS_LABELS,
)


class ParticipantPage(QWidget):
    """浏览活动、查看详情并报名。"""

    def __init__(self, context: AppContext, user: User) -> None:
        super().__init__()
        self._context = context
        self._user = user
        self._details: list[ActivityDetail] = []
        self._visible: list[ActivityDetail] = []

        title = QLabel("发现活动")
        title.setObjectName("PageTitle")
        hint = QLabel("按开始时间排序；名额已满的活动可加入候补。")
        hint.setObjectName("PageHint")

        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索活动名称")
        self._search.setFixedWidth(260)
        self._search.textChanged.connect(self._apply_filter)

        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.reload)
        detail = QPushButton("查看详情 / 报名")
        detail.setObjectName("primary")
        detail.clicked.connect(self._open_detail)

        toolbar = QHBoxLayout()
        toolbar.addWidget(self._search)
        toolbar.addStretch(1)
        toolbar.addWidget(refresh)
        toolbar.addWidget(detail)

        self._table = make_table(["活动", "最近场次", "地点", "剩余名额", "场次状态"])
        self._table.doubleClicked.connect(self._open_detail)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addLayout(toolbar)
        layout.addWidget(self._table)

        self.reload()

    def reload(self) -> None:
        """重新拉取已发布活动。"""
        self._details = [
            self._context.activities.detail(activity.activity_id)
            for activity in self._context.activities.list_published()
        ]
        self._details.sort(
            key=lambda item: item.sessions[0].session.start_time
            if item.sessions
            else datetime.max
        )
        self._apply_filter()

    def _apply_filter(self) -> None:
        keyword = self._search.text().strip()
        rows = []
        self._table.setRowCount(0)
        visible: list[ActivityDetail] = []
        for detail in self._details:
            if keyword and keyword not in detail.activity.title:
                continue
            visible.append(detail)
            first = detail.sessions[0] if detail.sessions else None
            rows.append(
                [
                    detail.activity.title,
                    fmt_time(first.session.start_time) if first else "—",
                    first.session.venue if first else "—",
                    str(first.remaining) if first else "—",
                    status_label(SESSION_STATUS_LABELS, first.session.status)
                    if first
                    else "—",
                ]
            )
        fill_table(self._table, rows)
        self._table.clearSelection()
        self._visible = visible

    def _open_detail(self) -> None:
        index = selected_index(self._table)
        if index is None or index >= len(self._visible):
            return
        detail = self._visible[index]
        dialog = ActivityDialog(
            self._context, self._user, detail.activity.activity_id
        )
        dialog.exec()
        self.reload()
