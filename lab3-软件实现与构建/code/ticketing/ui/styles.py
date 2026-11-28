"""全局样式表。"""

APP_STYLE = """
QWidget {
    font-family: "Microsoft YaHei", "SimHei", "PingFang SC";
    font-size: 13px;
    color: #1F2937;
}
QMainWindow, QDialog { background: #F5F7FB; }
QLabel#PageTitle { font-size: 20px; font-weight: 600; }
QLabel#PageHint { color: #6B7280; }
QLabel#SectionTitle { font-size: 15px; font-weight: 600; }
QLabel#Metric { font-size: 22px; font-weight: 700; color: #2F6BFF; }
QLabel#Error { color: #EF4444; }
QLabel#Success { color: #047857; }

QPushButton {
    background: #FFFFFF;
    border: 1px solid #D9DEE8;
    border-radius: 6px;
    padding: 6px 14px;
}
QPushButton:hover { border-color: #2F6BFF; color: #2F6BFF; }
QPushButton:disabled { color: #B6BDC9; border-color: #E5E7EB; }
QPushButton#primary {
    background: #2F6BFF;
    border-color: #2F6BFF;
    color: #FFFFFF;
}
QPushButton#primary:hover { background: #1E4FD8; }
QPushButton#primary:disabled {
    background: #C7D4F8;
    border-color: #C7D4F8;
    color: #FFFFFF;
}
QPushButton#danger { color: #EF4444; border-color: #FCA5A5; }

QLineEdit, QComboBox, QDateTimeEdit, QSpinBox, QTextEdit, QPlainTextEdit {
    background: #FFFFFF;
    border: 1px solid #D9DEE8;
    border-radius: 6px;
    padding: 5px 8px;
}
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus { border-color: #2F6BFF; }

QTableWidget {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 8px;
    gridline-color: #F1F3F7;
    selection-background-color: #EEF4FF;
    selection-color: #1F2937;
}
QHeaderView::section {
    background: #FAFBFD;
    border: none;
    border-bottom: 1px solid #E5E7EB;
    padding: 8px;
    font-weight: 500;
    color: #6B7280;
}

QTabWidget::pane {
    border: 1px solid #E5E7EB;
    border-radius: 8px;
    background: #FFFFFF;
}
QTabBar::tab {
    padding: 8px 20px;
    background: transparent;
    color: #6B7280;
}
QTabBar::tab:selected { color: #2F6BFF; font-weight: 500; }

QGroupBox {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 10px;
    margin-top: 12px;
    padding-top: 10px;
}
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 4px; color: #6B7280; }
"""
