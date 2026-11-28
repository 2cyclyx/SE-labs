"""参与者：我的报名与候补。"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ticketing.application.checkin_service import make_checkin_code
from ticketing.application.dto import RegistrationView, WaitlistView
from ticketing.context import AppContext
from ticketing.domain.errors import DomainError
from ticketing.domain.user import User
from ticketing.ui.widgets import (
    confirm,
    fill_table,
    fmt_time,
    make_table,
    selected_index,
    show_error,
    show_info,
    status_label,
    CheckInCodeDialog,
    REGISTRATION_STATUS_LABELS,
)


class MyRegistrationsPage(QWidget):
    """查看报名状态、签到码与候补进度。"""

    def __init__(self, context: AppContext, user: User) -> None:
        super().__init__()
        self._context = context
        self._user = user
        self._registrations: list[RegistrationView] = []
        self._waitlists: list[WaitlistView] = []

        title = QLabel("我的报名")
        title.setObjectName("PageTitle")
        hint = QLabel("开场前可取消报名；候补递补需在通知后 1 小时内确认。")
        hint.setObjectName("PageHint")

        self._reg_table = make_table(["活动", "场次", "票种", "状态", "报名时间"])
        self._wait_table = make_table(["活动", "场次", "票种", "排位", "确认截止"])

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addWidget(self._build_registration_box(), 3)
        layout.addWidget(self._build_waitlist_box(), 2)

        self.reload()

    def _build_registration_box(self) -> QGroupBox:
        box = QGroupBox("报名记录")
        code_button = QPushButton("查看签到码")
        code_button.clicked.connect(self._show_code)
        cancel_button = QPushButton("取消报名")
        cancel_button.setObjectName("danger")
        cancel_button.clicked.connect(self._cancel_registration)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(code_button)
        buttons.addWidget(cancel_button)

        layout = QVBoxLayout(box)
        layout.addWidget(self._reg_table)
        layout.addLayout(buttons)
        return box

    def _build_waitlist_box(self) -> QGroupBox:
        box = QGroupBox("候补记录")
        confirm_button = QPushButton("确认递补")
        confirm_button.setObjectName("primary")
        confirm_button.clicked.connect(self._confirm_waitlist)
        drop_button = QPushButton("放弃候补")
        drop_button.clicked.connect(self._cancel_waitlist)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(confirm_button)
        buttons.addWidget(drop_button)

        layout = QVBoxLayout(box)
        layout.addWidget(self._wait_table)
        layout.addLayout(buttons)
        return box

    def reload(self) -> None:
        """刷新两张表。"""
        self._registrations = self._context.registrations.my_registrations(self._user)
        self._waitlists = self._context.waitlists.my_waitlist(self._user)

        fill_table(
            self._reg_table,
            [
                [
                    view.activity.title,
                    fmt_time(view.session.start_time),
                    view.ticket.name,
                    status_label(REGISTRATION_STATUS_LABELS, view.registration.status),
                    fmt_time(view.registration.created_at),
                ]
                for view in self._registrations
            ],
        )
        fill_table(
            self._wait_table,
            [
                [
                    view.activity.title,
                    fmt_time(view.session.start_time),
                    view.ticket.name,
                    f"第 {view.position} 位",
                    fmt_time(view.entry.confirm_deadline)
                    if view.entry.confirm_deadline
                    else "等待名额释放",
                ]
                for view in self._waitlists
            ],
        )

    def _show_code(self) -> None:
        index = selected_index(self._reg_table)
        if index is None:
            return
        registration = self._registrations[index].registration
        if not registration.is_active:
            show_info(self, "该报名当前不可用")
            return
        code = make_checkin_code(registration.reg_id, registration.request_no)
        CheckInCodeDialog(code, self).exec()

    def _cancel_registration(self) -> None:
        index = selected_index(self._reg_table)
        if index is None:
            return
        registration = self._registrations[index].registration
        if not confirm(self, "取消后名额立即释放，且 24 小时内不能再次报名该场次。确定取消吗？"):
            return
        try:
            self._context.registrations.cancel(self._user, registration.reg_id)
        except DomainError as error:
            show_error(self, str(error))
            return
        self.reload()

    def _confirm_waitlist(self) -> None:
        index = selected_index(self._wait_table)
        if index is None:
            return
        entry = self._waitlists[index].entry
        try:
            self._context.waitlists.confirm(self._user, entry.wait_id)
        except DomainError as error:
            show_error(self, str(error))
            return
        self.reload()
        show_info(self, "已确认递补，报名成功。")

    def _cancel_waitlist(self) -> None:
        index = selected_index(self._wait_table)
        if index is None:
            return
        entry = self._waitlists[index].entry
        try:
            self._context.waitlists.cancel(self._user, entry.wait_id)
        except DomainError as error:
            show_error(self, str(error))
            return
        self.reload()
