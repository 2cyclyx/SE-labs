"""数据统计与名单导出。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ticketing.application.dto import SessionSummary
from ticketing.context import AppContext
from ticketing.domain.activity import Activity
from ticketing.domain.errors import DomainError
from ticketing.ui.widgets import (
    fill_table,
    fmt_time,
    make_table,
    selected_index,
    show_error,
    show_info,
)


class StatisticsPage(QWidget):  # pylint: disable=too-many-instance-attributes
    """按活动查看统计，并导出某场次名单。"""

    def __init__(
        self,
        context: AppContext,
        activities_provider: Callable[[], list[Activity]],
    ) -> None:
        super().__init__()
        self._context = context
        self._provider = activities_provider
        self._activities: list[Activity] = []
        self._summaries: list[SessionSummary] = []

        title = QLabel("数据统计")
        title.setObjectName("PageTitle")
        hint = QLabel("核销率 = 已核销人数 ÷ 已确认报名人数（含已核销与缺席）。")
        hint.setObjectName("PageHint")

        self._activity_box = QComboBox()
        self._activity_box.currentIndexChanged.connect(self._refresh)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.reload)

        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("活动"))
        toolbar.addWidget(self._activity_box, 1)
        toolbar.addWidget(refresh)

        self._metric_confirmed = QLabel("0")
        self._metric_confirmed.setObjectName("Metric")
        self._metric_checked = QLabel("0")
        self._metric_checked.setObjectName("Metric")
        self._metric_rate = QLabel("0%")
        self._metric_rate.setObjectName("Metric")
        self._metric_promoted = QLabel("0")
        self._metric_promoted.setObjectName("Metric")

        metrics = QHBoxLayout()
        for label, value in (
            ("已确认报名", self._metric_confirmed),
            ("已核销", self._metric_checked),
            ("核销率", self._metric_rate),
            ("候补转正", self._metric_promoted),
        ):
            metrics.addWidget(self._metric_card(label, value))

        self._session_table = make_table(
            ["场次", "已确认", "已核销", "核销率", "候补转正", "缺席"]
        )
        self._trend_table = make_table(["日期", "新增报名"])

        export = QPushButton("导出所选场次名单")
        export.setObjectName("primary")
        export.clicked.connect(self._export)
        export_row = QHBoxLayout()
        export_row.addStretch(1)
        export_row.addWidget(export)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addLayout(toolbar)
        layout.addLayout(metrics)
        layout.addWidget(self._group("分场次统计", self._session_table), 3)
        layout.addWidget(self._group("每日新增报名", self._trend_table), 2)
        layout.addLayout(export_row)

        self.reload()

    @staticmethod
    def _metric_card(label: str, value: QLabel) -> QGroupBox:
        box = QGroupBox(label)
        inner = QVBoxLayout(box)
        inner.addWidget(value)
        return box

    @staticmethod
    def _group(title: str, widget: QWidget) -> QGroupBox:
        box = QGroupBox(title)
        inner = QVBoxLayout(box)
        inner.addWidget(widget)
        return box

    def reload(self) -> None:
        """刷新活动下拉框。"""
        self._activities = self._provider()
        self._activity_box.blockSignals(True)
        self._activity_box.clear()
        for activity in self._activities:
            self._activity_box.addItem(activity.title, activity.activity_id)
        self._activity_box.blockSignals(False)
        self._refresh()

    def _refresh(self) -> None:
        activity_id = self._activity_box.currentData()
        if activity_id is None:
            self._summaries = []
            fill_table(self._session_table, [])
            fill_table(self._trend_table, [])
            return

        self._summaries = self._context.statistics.session_summaries(int(activity_id))
        fill_table(
            self._session_table,
            [
                [
                    fmt_time(item.session.start_time),
                    str(item.confirmed),
                    str(item.checked_in),
                    f"{item.check_in_rate:.1%}",
                    str(item.promoted),
                    str(item.absent),
                ]
                for item in self._summaries
            ],
        )
        fill_table(
            self._trend_table,
            [
                [day, str(count)]
                for day, count in self._context.statistics.daily_trend(int(activity_id))
            ],
        )

        confirmed = sum(item.confirmed for item in self._summaries)
        checked = sum(item.checked_in for item in self._summaries)
        promoted = sum(item.promoted for item in self._summaries)
        self._metric_confirmed.setText(str(confirmed))
        self._metric_checked.setText(str(checked))
        self._metric_rate.setText(f"{(checked / confirmed) if confirmed else 0:.1%}")
        self._metric_promoted.setText(str(promoted))

    def _export(self) -> None:
        index = selected_index(self._session_table)
        if index is None or index >= len(self._summaries):
            show_info(self, "请先在分场次统计中选择一个场次")
            return
        directory = QFileDialog.getExistingDirectory(self, "选择导出目录")
        if not directory:
            return
        session_id = self._summaries[index].session.session_id
        try:
            paths = self._context.export.export_session(int(session_id), Path(directory))
        except DomainError as error:
            show_error(self, str(error))
            return
        show_info(self, f"已导出 {len(paths)} 个文件到\n{directory}")
