"""界面控制器：登录与主窗口之间的切换。"""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

from ticketing.context import AppContext
from ticketing.domain.user import User
from ticketing.ui.login_window import LoginWindow
from ticketing.ui.main_window import MainWindow


class Application:
    """持有登录窗口与主窗口的生命周期。"""

    def __init__(self, context: AppContext) -> None:
        self._context = context
        self._login: LoginWindow | None = None
        self._main: MainWindow | None = None

    def run(self) -> int:
        """显示登录窗口并进入事件循环。"""
        self._show_login()
        app = QApplication.instance()
        if app is None:  # pragma: no cover - 入口已创建 QApplication
            return 1
        return app.exec()

    def _show_login(self) -> None:
        self._login = LoginWindow(self._context)
        self._login.logged_in.connect(self._on_login)
        self._login.show()

    def _on_login(self, user: User) -> None:
        self._main = MainWindow(self._context, user)
        self._main.logout_requested.connect(self._on_logout)
        self._main.show()
        if self._login is not None:
            self._login.close()

    def _on_logout(self) -> None:
        if self._main is not None:
            self._main.close()
            self._main = None
        self._show_login()
