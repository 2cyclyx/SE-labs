"""主窗口：按角色装配页签。"""

from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ticketing.context import AppContext
from ticketing.domain.enums import Role
from ticketing.domain.user import User
from ticketing.ui.admin_page import AdminPage
from ticketing.ui.checkin_page import CheckInPage
from ticketing.ui.my_registrations_page import MyRegistrationsPage
from ticketing.ui.organizer_page import OrganizerPage
from ticketing.ui.participant_page import ParticipantPage
from ticketing.ui.statistics_page import StatisticsPage
from ticketing.ui.widgets import ROLE_LABELS, status_label

TICK_INTERVAL_MS = 30_000


class MainWindow(QMainWindow):
    """主界面，页签内容由角色决定。"""

    logout_requested = Signal()

    def __init__(self, context: AppContext, user: User) -> None:
        super().__init__()
        self._context = context
        self._user = user
        self.setWindowTitle(f"猫团票务 · {user.name}")
        self.resize(1180, 760)

        context.scheduler.tick()

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_header())

        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)
        self._tabs.currentChanged.connect(self._on_tab_changed)
        layout.addWidget(self._tabs, 1)
        self.setCentralWidget(central)

        self._build_pages()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_INTERVAL_MS)

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("Header")
        header.setStyleSheet(
            "QWidget#Header { background: #FFFFFF; border-bottom: 1px solid #E5E7EB; }"
        )
        row = QHBoxLayout(header)
        row.setContentsMargins(20, 10, 20, 10)

        brand = QLabel("猫团票务")
        brand.setObjectName("PageTitle")
        account = QLabel(
            f"{self._user.name} · {status_label(ROLE_LABELS, self._user.role)}"
        )
        account.setObjectName("PageHint")

        logout = QPushButton("退出登录")
        logout.clicked.connect(self.logout_requested.emit)

        row.addWidget(brand)
        row.addSpacing(18)
        row.addWidget(account)
        row.addStretch(1)
        row.addWidget(logout)
        return header

    def _build_pages(self) -> None:
        context, user = self._context, self._user
        if user.role is Role.PARTICIPANT:
            self._tabs.addTab(ParticipantPage(context, user), "发现活动")
            self._tabs.addTab(MyRegistrationsPage(context, user), "我的报名")
        elif user.role is Role.VERIFIER:
            self._tabs.addTab(CheckInPage(context, user), "现场核销")
        elif user.role is Role.ORGANIZER:
            self._tabs.addTab(OrganizerPage(context, user), "活动管理")
            self._tabs.addTab(
                StatisticsPage(
                    context,
                    lambda: context.activities.list_for_organizer(user),
                ),
                "数据统计",
            )
        elif user.role is Role.ADMIN:
            self._tabs.addTab(AdminPage(context, user), "活动审核")
            self._tabs.addTab(
                StatisticsPage(context, context.activities.list_published),
                "数据统计",
            )

    def _on_tab_changed(self, index: int) -> None:
        """切换页签时立即刷新，避免看到上一次加载的旧数据。"""
        page = self._tabs.widget(index)
        reload_page = getattr(page, "reload", None)
        if callable(reload_page):
            reload_page()

    def _tick(self) -> None:
        self._context.scheduler.tick()
        page = self._tabs.currentWidget()
        reload_page = getattr(page, "reload", None)
        if callable(reload_page):
            reload_page()
