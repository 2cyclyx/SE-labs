"""检票人员：现场核销。"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ticketing.context import AppContext
from ticketing.domain.errors import DomainError
from ticketing.domain.user import User
from ticketing.ui.widgets import (
    fill_table,
    fmt_time,
    make_table,
    status_label,
    REGISTRATION_STATUS_LABELS,
)


class CheckInPage(QWidget):
    """扫码核销与本场名单。"""

    def __init__(self, context: AppContext, user: User) -> None:
        super().__init__()
        self._context = context
        self._user = user
        self._options = []

        title = QLabel("现场核销")
        title.setObjectName("PageTitle")
        hint = QLabel("输入或粘贴签到码后核销；重复扫码会提示首次核销时间。")
        hint.setObjectName("PageHint")

        self._session_box = QComboBox()
        self._code = QLineEdit()
        self._code.setPlaceholderText("签到码，如 MAOTUAN:12:8f3c…")
        check_button = QPushButton("核销")
        check_button.setObjectName("primary")
        check_button.clicked.connect(self._check_in)
        refresh_button = QPushButton("刷新名单")
        refresh_button.clicked.connect(self._reload_roster)

        self._result = QLabel("等待核销")
        self._result.setObjectName("SectionTitle")
        self._result.setWordWrap(True)

        form = QHBoxLayout()
        form.addWidget(self._session_box, 2)
        form.addWidget(self._code, 3)
        form.addWidget(check_button)
        form.addWidget(refresh_button)

        self._roster = make_table(["姓名", "手机号", "票种", "状态", "核销时间"])

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addLayout(form)
        layout.addWidget(self._result)
        layout.addWidget(self._roster, 1)

        self.reload()

    def reload(self) -> None:
        """重新加载授权场次。"""
        self._options = self._context.checkin.authorized_sessions(self._user)
        self._session_box.clear()
        for option in self._options:
            session = option.session
            self._session_box.addItem(
                f"{option.activity.title}　{session.start_time:%m-%d %H:%M}"
                f"　{session.venue}",
                session.session_id,
            )
        self._reload_roster()

    def _current_session_id(self) -> int | None:
        data = self._session_box.currentData()
        return int(data) if data is not None else None

    def _reload_roster(self) -> None:
        session_id = self._current_session_id()
        if session_id is None:
            fill_table(self._roster, [])
            return
        try:
            entries = self._context.checkin.session_roster(self._user, session_id)
        except DomainError as error:
            self._result.setText(str(error))
            fill_table(self._roster, [])
            return
        fill_table(
            self._roster,
            [
                [
                    item.user_name,
                    item.phone,
                    item.ticket_name,
                    status_label(REGISTRATION_STATUS_LABELS, item.status),
                    fmt_time(item.checked_in_at),
                ]
                for item in entries
            ],
        )

    def _check_in(self) -> None:
        session_id = self._current_session_id()
        code = self._code.text().strip()
        if session_id is None or not code:
            return
        try:
            result = self._context.checkin.check_in(self._user, session_id, code)
        except DomainError as error:
            self._result.setStyleSheet("color: #EF4444;")
            self._result.setText(str(error))
            return

        if result.duplicate:
            self._result.setStyleSheet("color: #B45309;")
            self._result.setText(
                f"{result.user_name}（{result.ticket_name}）已于 "
                f"{fmt_time(result.checked_in_at)} 核销，本次不重复计数。"
            )
        else:
            self._result.setStyleSheet("color: #047857;")
            self._result.setText(
                f"{result.user_name}（{result.ticket_name}）核销成功。"
            )
        self._code.clear()
        self._reload_roster()
