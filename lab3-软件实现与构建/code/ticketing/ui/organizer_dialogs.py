"""组织者使用的表单对话框。"""

from __future__ import annotations

from PySide6.QtCore import QDateTime
from PySide6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ticketing.application.dto import SessionSpec, TicketSpec
from ticketing.context import AppContext
from ticketing.domain.errors import DomainError
from ticketing.domain.user import User
from ticketing.ui.widgets import (
    VERIFIER_STATUS_LABELS,
    fill_table,
    make_table,
    show_error,
    status_label,
)


def _date_edit(value: QDateTime) -> QDateTimeEdit:
    editor = QDateTimeEdit(value)
    editor.setDisplayFormat("yyyy-MM-dd HH:mm")
    editor.setCalendarPopup(True)
    return editor


class ActivityFormDialog(QDialog):
    """新建活动。"""

    def __init__(self, context: AppContext, organizer: User, parent: QWidget | None = None):
        super().__init__(parent)
        self._context = context
        self._organizer = organizer
        self.setWindowTitle("新建活动")
        self.setMinimumWidth(420)

        self._title = QLineEdit()
        self._description = QPlainTextEdit()
        self._description.setFixedHeight(100)
        self._error = QLabel()
        self._error.setObjectName("Error")

        form = QFormLayout()
        form.addRow("活动名称", self._title)
        form.addRow("活动介绍", self._description)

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
            self._context.activities.create_activity(
                self._organizer,
                self._title.text().strip(),
                self._description.toPlainText().strip(),
            )
        except DomainError as error:
            self._error.setText(str(error))
            return
        self.accept()


class SessionFormDialog(QDialog):
    """为活动添加场次。"""

    def __init__(
        self,
        context: AppContext,
        organizer: User,
        activity_id: int,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._context = context
        self._organizer = organizer
        self._activity_id = activity_id
        self.setWindowTitle("添加场次")
        self.setMinimumWidth(420)

        now = QDateTime.currentDateTime()
        self._start = _date_edit(now.addDays(7))
        self._end = _date_edit(now.addDays(7).addSecs(7200))
        self._reg_start = _date_edit(now)
        self._reg_deadline = _date_edit(now.addDays(7).addSecs(-7200))
        self._venue = QLineEdit("逸夫楼报告厅")
        self._capacity = QSpinBox()
        self._capacity.setRange(1, 100000)
        self._capacity.setValue(200)
        self._error = QLabel()
        self._error.setObjectName("Error")

        form = QFormLayout()
        form.addRow("开始时间", self._start)
        form.addRow("结束时间", self._end)
        form.addRow("报名开始", self._reg_start)
        form.addRow("报名截止", self._reg_deadline)
        form.addRow("地点", self._venue)
        form.addRow("容量", self._capacity)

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
        spec = SessionSpec(
            start_time=self._start.dateTime().toPython(),
            end_time=self._end.dateTime().toPython(),
            venue=self._venue.text().strip(),
            capacity=self._capacity.value(),
            reg_start_time=self._reg_start.dateTime().toPython(),
            reg_deadline=self._reg_deadline.dateTime().toPython(),
        )
        try:
            self._context.activities.add_session(self._organizer, self._activity_id, spec)
        except DomainError as error:
            self._error.setText(str(error))
            return
        self.accept()


class TicketFormDialog(QDialog):
    """为场次添加票种。"""

    def __init__(self, context, organizer, sessions, parent: QWidget | None = None):
        super().__init__(parent)
        self._context = context
        self._organizer = organizer
        self.setWindowTitle("添加票种")
        self.setMinimumWidth(420)

        self._session_box = QComboBox()
        for session in sessions:
            self._session_box.addItem(
                f"{session.start_time:%Y-%m-%d %H:%M}　{session.venue}",
                session.session_id,
            )
        self._name = QLineEdit("普通票")
        self._price = QDoubleSpinBox()
        self._price.setRange(0, 100000)
        self._price.setDecimals(2)
        self._price.setPrefix("¥ ")
        self._quota = QSpinBox()
        self._quota.setRange(1, 100000)
        self._quota.setValue(100)
        self._fields = QLineEdit()
        self._fields.setPlaceholderText("如：学号,院系，留空表示只需基本信息")
        self._error = QLabel()
        self._error.setObjectName("Error")

        form = QFormLayout()
        form.addRow("场次", self._session_box)
        form.addRow("票种名称", self._name)
        form.addRow("价格", self._price)
        form.addRow("名额", self._quota)
        form.addRow("需填字段", self._fields)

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
        session_id = self._session_box.currentData()
        if session_id is None:
            return
        spec = TicketSpec(
            name=self._name.text().strip(),
            price_cents=int(self._price.value() * 100),
            quota=self._quota.value(),
            required_fields=self._fields.text().strip(),
        )
        try:
            self._context.activities.add_ticket_type(
                self._organizer, int(session_id), spec
            )
        except DomainError as error:
            self._error.setText(str(error))
            return
        self.accept()


class VerifierDialog(QDialog):
    """邀请检票人员并查看已邀请列表。"""

    def __init__(self, context, organizer, sessions, parent: QWidget | None = None):
        super().__init__(parent)
        self._context = context
        self._organizer = organizer
        self._sessions = sessions
        self.setWindowTitle("检票人员授权")
        self.setMinimumSize(620, 460)

        self._session_box = QComboBox()
        for session in sessions:
            self._session_box.addItem(
                f"{session.start_time:%Y-%m-%d %H:%M}　{session.venue}",
                session.session_id,
            )
        self._session_box.currentIndexChanged.connect(self._reload)
        self._name = QLineEdit()
        self._name.setPlaceholderText("检票员姓名")
        self._phone = QLineEdit()
        self._phone.setPlaceholderText("手机号")

        invite = QPushButton("发送邀请")
        invite.setObjectName("primary")
        invite.clicked.connect(self._invite)

        self._table = make_table(["姓名", "手机号", "状态", "邀请令牌"])
        self._hint = QLabel(
            "对方需使用邀请令牌在此设置口令后才能登录：登录页的检票员账号不接受自助注册。"
        )
        self._hint.setObjectName("PageHint")
        self._hint.setWordWrap(True)

        form = QFormLayout()
        form.addRow("场次", self._session_box)
        form.addRow("姓名", self._name)
        form.addRow("手机号", self._phone)

        close_button = QPushButton("关闭")
        close_button.clicked.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(invite)
        layout.addWidget(self._table)
        layout.addWidget(self._hint)
        layout.addWidget(close_button)

        self._reload()

    def _current_session_id(self) -> int | None:
        data = self._session_box.currentData()
        return int(data) if data is not None else None

    def _reload(self) -> None:
        session_id = self._current_session_id()
        if session_id is None:
            return
        records = self._context.verifiers.list_for_session(self._organizer, session_id)
        rows = []
        for record in records:
            user = self._context.auth.get_user(record.user_id)
            rows.append(
                [
                    user.name if user else str(record.user_id),
                    user.phone if user else "—",
                    status_label(VERIFIER_STATUS_LABELS, record.status),
                    record.invite_token,
                ]
            )
        fill_table(self._table, rows)

    def _invite(self) -> None:
        session_id = self._current_session_id()
        if session_id is None:
            return
        try:
            self._context.verifiers.invite(
                self._organizer,
                session_id,
                self._name.text().strip(),
                self._phone.text().strip(),
            )
        except DomainError as error:
            show_error(self, str(error))
            return
        self._name.clear()
        self._phone.clear()
        self._reload()
