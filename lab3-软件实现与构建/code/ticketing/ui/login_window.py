"""登录与注册窗口。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ticketing.context import AppContext
from ticketing.domain.errors import DomainError
from ticketing.domain.user import User


class RegisterDialog(QDialog):
    """参与者自助注册。"""

    def __init__(self, context: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._user: User | None = None
        self.setWindowTitle("注册参与者账号")
        self.setMinimumWidth(360)

        self._name = QLineEdit()
        self._phone = QLineEdit()
        self._password = QLineEdit()
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._error = QLabel()
        self._error.setObjectName("Error")

        form = QFormLayout()
        form.addRow("姓名", self._name)
        form.addRow("手机号", self._phone)
        form.addRow("密码", self._password)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._submit)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._error)
        layout.addWidget(buttons)

    def registered_user(self) -> User | None:
        """注册成功后的账号，供登录窗口回填。"""
        return self._user

    def _submit(self) -> None:
        try:
            self._user = self._context.auth.register_participant(
                self._phone.text().strip(),
                self._password.text(),
                self._name.text().strip(),
            )
        except DomainError as error:
            self._error.setText(str(error))
            return
        self.accept()


class AcceptInviteDialog(QDialog):
    """检票人员凭邀请令牌设置口令。"""

    def __init__(self, context: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._user: User | None = None
        self.setWindowTitle("激活检票邀请")
        self.setMinimumWidth(360)

        self._token = QLineEdit()
        self._token.setPlaceholderText("组织者提供的邀请令牌")
        self._password = QLineEdit()
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._password.setPlaceholderText("设置登录密码")
        self._error = QLabel()
        self._error.setObjectName("Error")

        form = QFormLayout()
        form.addRow("邀请令牌", self._token)
        form.addRow("新密码", self._password)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._submit)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._error)
        layout.addWidget(buttons)

    def activated_user(self) -> User | None:
        """激活成功的账号。"""
        return self._user

    def _submit(self) -> None:
        try:
            user = self._context.verifiers.accept(
                self._token.text().strip(), self._password.text()
            )
        except DomainError as error:
            self._error.setText(str(error))
            return
        self._user = user
        self.accept()


class LoginWindow(QWidget):
    """登录窗口，登录成功后发出 ``logged_in``。"""

    logged_in = Signal(object)

    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self._context = context
        self.setWindowTitle("猫团票务 · 登录")
        self.setMinimumSize(880, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._build_body())

    def _build_body(self) -> QWidget:
        card = QFrame()
        card.setObjectName("LoginCard")
        card.setFixedWidth(380)
        card.setStyleSheet(
            "QFrame#LoginCard { background: #FFFFFF; border: 1px solid #E5E7EB;"
            " border-radius: 14px; }"
        )
        inner = QVBoxLayout(card)
        inner.setContentsMargins(34, 36, 34, 32)
        inner.setSpacing(14)

        title = QLabel("猫团票务")
        title.setObjectName("PageTitle")
        subtitle = QLabel("活动票务与报名系统 · 桌面版")
        subtitle.setObjectName("PageHint")

        self._phone = QLineEdit()
        self._phone.setPlaceholderText("手机号")
        self._password = QLineEdit()
        self._password.setPlaceholderText("密码")
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._error = QLabel()
        self._error.setObjectName("Error")
        self._error.setWordWrap(True)

        login_button = QPushButton("登 录")
        login_button.setObjectName("primary")
        login_button.clicked.connect(self._login)
        register_button = QPushButton("注册参与者账号")
        register_button.clicked.connect(self._register)
        invite_button = QPushButton("激活检票邀请")
        invite_button.clicked.connect(self._accept_invite)

        hint = QLabel(
            "首次运行可用管理员账号 13900000000 / admin123 登录，"
            "由管理员开通组织者账号。"
        )
        hint.setObjectName("PageHint")
        hint.setWordWrap(True)

        inner.addWidget(title)
        inner.addWidget(subtitle)
        inner.addSpacing(10)
        inner.addWidget(self._phone)
        inner.addWidget(self._password)
        inner.addWidget(self._error)
        inner.addWidget(login_button)
        inner.addWidget(register_button)
        inner.addWidget(invite_button)
        inner.addSpacing(6)
        inner.addWidget(hint)

        wrapper = QWidget()
        outer = QVBoxLayout(wrapper)
        outer.addStretch(1)
        row = QVBoxLayout()
        row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(card, alignment=Qt.AlignmentFlag.AlignCenter)
        outer.addLayout(row)
        outer.addStretch(1)
        return wrapper

    def _login(self) -> None:
        self._error.clear()
        try:
            user = self._context.auth.login(
                self._phone.text().strip(), self._password.text()
            )
        except DomainError as error:
            self._error.setText(str(error))
            return
        self.logged_in.emit(user)

    def _accept_invite(self) -> None:
        dialog = AcceptInviteDialog(self._context, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            user = dialog.activated_user()
            if user is not None:
                self._phone.setText(user.phone)
                self._error.setStyleSheet("color: #047857;")
                self._error.setText("账号已激活，请使用新密码登录")

    def _register(self) -> None:
        dialog = RegisterDialog(self._context, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            user = dialog.registered_user()
            if user is not None:
                self._phone.setText(user.phone)
                self._error.setStyleSheet("color: #047857;")
                self._error.setText("注册成功，请使用新账号登录")
