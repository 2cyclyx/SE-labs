"""组织者：活动管理工作台。"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ticketing.application.dto import ActivityDetail
from ticketing.context import AppContext
from ticketing.domain.errors import DomainError
from ticketing.domain.user import User
from ticketing.ui.organizer_dialogs import (
    ActivityFormDialog,
    SessionFormDialog,
    TicketFormDialog,
    VerifierDialog,
)
from ticketing.ui.widgets import (
    fill_table,
    fmt_time,
    make_table,
    selected_index,
    show_error,
    show_info,
    status_label,
    ACTIVITY_STATUS_LABELS,
)


class OrganizerPage(QWidget):
    """活动列表与常用操作。"""

    def __init__(self, context: AppContext, user: User) -> None:
        super().__init__()
        self._context = context
        self._user = user
        self._details: list[ActivityDetail] = []

        title = QLabel("活动管理")
        title.setObjectName("PageTitle")
        hint = QLabel("创建活动与场次、设置票种后提交审核；关键信息修改会触发重新审核。")
        hint.setObjectName("PageHint")

        toolbar = QHBoxLayout()
        for text, slot, primary in (
            ("新建活动", self._create_activity, True),
            ("添加场次", self._add_session, False),
            ("添加票种", self._add_ticket, False),
            ("提交审核", self._submit_audit, False),
            ("检票授权", self._manage_verifiers, False),
        ):
            button = QPushButton(text)
            if primary:
                button.setObjectName("primary")
            button.clicked.connect(slot)
            toolbar.addWidget(button)
        toolbar.addStretch(1)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.reload)
        toolbar.addWidget(refresh)

        self._table = make_table(["活动", "状态", "场次", "最近更新"])
        self._table.doubleClicked.connect(self._show_detail)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addLayout(toolbar)
        layout.addWidget(self._table)

        self.reload()

    def reload(self) -> None:
        """重新加载本组织者的活动。"""
        activities = self._context.activities.list_for_organizer(self._user)
        self._details = [
            self._context.activities.detail(item.activity_id) for item in activities
        ]
        fill_table(
            self._table,
            [
                [
                    detail.activity.title,
                    status_label(ACTIVITY_STATUS_LABELS, detail.activity.status),
                    str(len(detail.sessions)),
                    fmt_time(detail.activity.updated_at),
                ]
                for detail in self._details
            ],
        )
        self._table.clearSelection()

    def _selected(self) -> ActivityDetail | None:
        index = selected_index(self._table)
        if index is None or index >= len(self._details):
            return None
        return self._details[index]

    def _create_activity(self) -> None:
        dialog = ActivityFormDialog(self._context, self._user, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.reload()

    def _add_session(self) -> None:
        detail = self._selected()
        if detail is None:
            show_info(self, "请先在列表中选择一个活动")
            return
        dialog = SessionFormDialog(
            self._context, self._user, detail.activity.activity_id, self
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.reload()

    def _add_ticket(self) -> None:
        detail = self._selected()
        if detail is None:
            show_info(self, "请先在列表中选择一个活动")
            return
        sessions = [view.session for view in detail.sessions]
        if not sessions:
            show_info(self, "请先为活动添加场次")
            return
        dialog = TicketFormDialog(self._context, self._user, sessions, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.reload()

    def _submit_audit(self) -> None:
        detail = self._selected()
        if detail is None:
            show_info(self, "请先在列表中选择一个活动")
            return
        try:
            self._context.activities.submit_audit(
                self._user, detail.activity.activity_id
            )
        except DomainError as error:
            show_error(self, str(error))
            return
        self.reload()
        show_info(self, "已提交审核，请等待平台管理员处理。")

    def _manage_verifiers(self) -> None:
        detail = self._selected()
        if detail is None:
            show_info(self, "请先在列表中选择一个活动")
            return
        sessions = [view.session for view in detail.sessions]
        if not sessions:
            show_info(self, "请先为活动添加场次")
            return
        VerifierDialog(self._context, self._user, sessions, self).exec()

    def _show_detail(self) -> None:
        detail = self._selected()
        if detail is None:
            return
        status = status_label(ACTIVITY_STATUS_LABELS, detail.activity.status)
        lines = [f"{detail.activity.title}　（{status}）"]
        if detail.activity.reject_reason:
            lines.append(f"驳回原因：{detail.activity.reject_reason}")
        for view in detail.sessions:
            tickets = "、".join(
                f"{item.ticket.name}({item.remaining}/{item.ticket.quota})"
                for item in view.tickets
            )
            lines.append(
                f"· {fmt_time(view.session.start_time)} {view.session.venue}"
                f"　容量 {view.session.capacity}　{tickets}"
            )
        show_info(self, "\n".join(lines))
