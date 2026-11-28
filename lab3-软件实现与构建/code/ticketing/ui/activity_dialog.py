"""活动详情与报名对话框。"""

from __future__ import annotations

import uuid

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ticketing.application.dto import ActivityDetail, SessionView
from ticketing.context import AppContext
from ticketing.domain.errors import DomainError
from ticketing.domain.user import User
from ticketing.ui.widgets import (
    fmt_time,
    money,
    show_error,
    show_info,
    status_label,
    REGISTRATION_STATUS_LABELS,
    SESSION_STATUS_LABELS,
)


class ActivityDialog(QDialog):  # pylint: disable=too-many-instance-attributes
    """展示活动详情，并完成报名或加入候补。"""

    def __init__(self, context: AppContext, user: User, activity_id: int) -> None:
        super().__init__()
        self._context = context
        self._user = user
        self._activity_id = activity_id
        self._detail: ActivityDetail | None = None
        self._session_views: list[SessionView] = []

        self.setWindowTitle("活动详情")
        self.setMinimumSize(620, 520)

        self._title = QLabel()
        self._title.setObjectName("PageTitle")
        self._title.setWordWrap(True)
        self._description = QLabel()
        self._description.setWordWrap(True)
        self._description.setObjectName("PageHint")

        self._session_box = QComboBox()
        self._session_box.currentIndexChanged.connect(self._on_session_changed)
        self._ticket_box = QComboBox()
        self._remaining = QLabel()
        self._remaining.setObjectName("PageHint")
        self._message = QLabel()
        self._message.setWordWrap(True)

        self._register_button = QPushButton("立即报名")
        self._register_button.setObjectName("primary")
        self._register_button.clicked.connect(self._register)
        self._waitlist_button = QPushButton("加入候补")
        self._waitlist_button.clicked.connect(self._join_waitlist)
        close_button = QPushButton("关闭")
        close_button.clicked.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.addWidget(self._title)
        layout.addWidget(self._description)
        layout.addWidget(self._section("选择场次"))
        layout.addWidget(self._session_box)
        layout.addWidget(self._section("选择票种"))
        layout.addWidget(self._ticket_box)
        layout.addWidget(self._remaining)
        layout.addWidget(self._message)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self._waitlist_button)
        buttons.addWidget(self._register_button)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

        self._load()

    @staticmethod
    def _section(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("SectionTitle")
        return label

    def _load(self) -> None:
        self._detail = self._context.activities.detail(self._activity_id)
        activity = self._detail.activity
        self._title.setText(activity.title)
        self._description.setText(activity.description or "（暂无活动介绍）")

        self._session_box.blockSignals(True)
        self._session_box.clear()
        self._session_views = self._detail.sessions
        for view in self._session_views:
            session = view.session
            self._session_box.addItem(
                f"{fmt_time(session.start_time)}　{session.venue}　"
                f"剩余 {view.remaining} / {session.capacity}"
            )
        self._session_box.blockSignals(False)
        self._on_session_changed()

    def _on_session_changed(self) -> None:
        self._ticket_box.clear()
        index = self._session_box.currentIndex()
        if index < 0 or index >= len(self._session_views):
            self._remaining.setText("暂无可报名场次")
            self._register_button.setEnabled(False)
            self._waitlist_button.setEnabled(False)
            return

        view = self._session_views[index]
        for ticket_view in view.tickets:
            self._ticket_box.addItem(
                f"{ticket_view.ticket.name}　{money(ticket_view.ticket.price_cents)}"
                f"　剩余 {ticket_view.remaining}",
                ticket_view.ticket.ticket_type_id,
            )
        state = status_label(SESSION_STATUS_LABELS, view.session.status)
        summary = f"场次状态：{state}　已报名 {view.confirmed} 人　剩余 {view.remaining} 席"
        session_id = view.session.session_id
        mine = self._context.registrations.my_registration(self._user, session_id)
        waiting = self._context.waitlists.my_entry(self._user, session_id)

        if mine is not None:
            summary += f"　｜　你已报名（{status_label(REGISTRATION_STATUS_LABELS, mine.status)}）"
            self._register_button.setEnabled(False)
            self._waitlist_button.setEnabled(False)
        elif waiting is not None:
            summary += "　｜　你已在候补队列"
            self._register_button.setEnabled(False)
            self._waitlist_button.setEnabled(False)
        else:
            self._register_button.setEnabled(view.remaining > 0 and view.tickets != [])
            self._waitlist_button.setEnabled(view.remaining <= 0)
        self._remaining.setText(summary)

    def _current_ticket_id(self) -> int | None:
        data = self._ticket_box.currentData()
        return int(data) if data is not None else None

    def _register(self) -> None:
        index = self._session_box.currentIndex()
        ticket_id = self._current_ticket_id()
        if index < 0 or ticket_id is None:
            return
        session_id = self._session_views[index].session.session_id
        try:
            registration = self._context.registrations.register(
                self._user, session_id, ticket_id, uuid.uuid4().hex
            )
        except DomainError as error:
            show_error(self, str(error))
            return

        self._message.setObjectName("Success")
        self._message.setStyleSheet("color: #047857;")
        self._message.setText(f"报名成功，报名编号 {registration.reg_id}")
        self._load()
        show_info(self, "报名成功，可在「我的报名」中查看签到码。")

    def _join_waitlist(self) -> None:
        index = self._session_box.currentIndex()
        ticket_id = self._current_ticket_id()
        if index < 0 or ticket_id is None:
            return
        session_id = self._session_views[index].session.session_id
        try:
            entry = self._context.waitlists.enqueue(self._user, session_id, ticket_id)
        except DomainError as error:
            show_error(self, str(error))
            return

        show_info(self, f"已加入候补，当前排位第 {entry.queue_no} 位。名额释放后会通知你。")
