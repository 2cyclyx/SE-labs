"""管理员：活动审核与机构账号开通。"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ticketing.context import AppContext
from ticketing.domain.activity import Activity
from ticketing.domain.errors import DomainError
from ticketing.domain.user import User
from ticketing.ui.widgets import (
    fill_table,
    fmt_time,
    make_table,
    selected_index,
    show_error,
    show_info,
)


class OrganizerAccountDialog(QDialog):
    """管理员开通机构账号。"""

    def __init__(self, context: AppContext, admin: User, parent: QWidget | None = None):
        super().__init__(parent)
        self._context = context
        self._admin = admin
        self.setWindowTitle("开通机构账号")
        self.setMinimumWidth(420)

        self._org_name = QLineEdit()
        self._qualification = QLineEdit("营业执照")
        self._name = QLineEdit()
        self._phone = QLineEdit()
        self._password = QLineEdit()
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._error = QLabel()
        self._error.setObjectName("Error")

        form = QFormLayout()
        form.addRow("机构名称", self._org_name)
        form.addRow("资质材料", self._qualification)
        form.addRow("联系人", self._name)
        form.addRow("手机号", self._phone)
        form.addRow("初始密码", self._password)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._submit)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._error)
        layout.addWidget(buttons)

    def _submit(self) -> None:
        try:
            self._context.auth.create_organizer(
                self._admin,
                org_name=self._org_name.text().strip(),
                qualification=self._qualification.text().strip(),
                phone=self._phone.text().strip(),
                password=self._password.text(),
                name=self._name.text().strip(),
            )
        except DomainError as error:
            self._error.setText(str(error))
            return
        self.accept()


class AdminPage(QWidget):
    """待审核队列与审核操作。"""

    def __init__(self, context: AppContext, user: User) -> None:
        super().__init__()
        self._context = context
        self._user = user
        self._pending: list[Activity] = []

        title = QLabel("活动审核")
        title.setObjectName("PageTitle")
        hint = QLabel("组织者提交的活动需审核通过后才能发布；驳回必须填写原因。")
        hint.setObjectName("PageHint")

        open_account = QPushButton("开通机构账号")
        open_account.clicked.connect(self._open_account)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.reload)

        toolbar = QHBoxLayout()
        toolbar.addWidget(open_account)
        toolbar.addStretch(1)
        toolbar.addWidget(refresh)

        self._table = make_table(["活动", "组织者", "提交时间"])
        self._table.itemSelectionChanged.connect(self._show_detail)
        self._table.itemClicked.connect(self._show_detail)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(150)

        self._reason = QLineEdit()
        self._reason.setPlaceholderText("驳回原因（驳回时必填）")
        approve = QPushButton("审核通过并发布")
        approve.setObjectName("primary")
        approve.clicked.connect(self._approve)
        reject = QPushButton("驳回")
        reject.setObjectName("danger")
        reject.clicked.connect(self._reject)

        actions = QHBoxLayout()
        actions.addWidget(self._reason, 1)
        actions.addWidget(approve)
        actions.addWidget(reject)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addLayout(toolbar)
        layout.addWidget(self._table, 2)
        layout.addWidget(self._detail, 1)
        layout.addLayout(actions)

        self.reload()

    def reload(self) -> None:
        """重新加载待审核活动。"""
        self._pending = self._context.activities.list_pending(self._user)
        rows = []
        for activity in self._pending:
            owner = self._context.auth.get_user(activity.owner_id)
            rows.append(
                [
                    activity.title,
                    owner.name if owner else "—",
                    fmt_time(activity.updated_at),
                ]
            )
        fill_table(self._table, rows)
        self._table.clearSelection()
        self._detail.clear()

    def _selected(self) -> Activity | None:
        index = selected_index(self._table)
        if index is None or index >= len(self._pending):
            return None
        return self._pending[index]

    def _show_detail(self) -> None:
        activity = self._selected()
        if activity is None:
            self._detail.clear()
            return
        detail = self._context.activities.detail(activity.activity_id)
        lines = [activity.title, activity.description or "（无介绍）", ""]
        for view in detail.sessions:
            tickets = "、".join(
                f"{item.ticket.name} {item.ticket.quota} 席" for item in view.tickets
            )
            lines.append(
                f"{fmt_time(view.session.start_time)}　{view.session.venue}"
                f"　容量 {view.session.capacity}　{tickets}"
            )
        self._detail.setPlainText("\n".join(lines))

    def _approve(self) -> None:
        activity = self._selected()
        if activity is None:
            show_info(self, "请先选择待审核的活动")
            return
        try:
            self._context.activities.audit(self._user, activity.activity_id, True)
        except DomainError as error:
            show_error(self, str(error))
            return
        self.reload()
        show_info(self, "已通过审核并发布。")

    def _reject(self) -> None:
        activity = self._selected()
        if activity is None:
            show_info(self, "请先选择待审核的活动")
            return
        try:
            self._context.activities.audit(
                self._user, activity.activity_id, False, self._reason.text().strip()
            )
        except DomainError as error:
            show_error(self, str(error))
            return
        self.reload()
        show_info(self, "已驳回，原因已记录。")

    def _open_account(self) -> None:
        dialog = OrganizerAccountDialog(self._context, self._user, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            show_info(self, "机构账号已开通。")
