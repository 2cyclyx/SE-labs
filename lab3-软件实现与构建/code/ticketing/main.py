"""应用入口：解析参数、装配依赖并启动界面。"""

from __future__ import annotations

import argparse
import sys

from PySide6.QtWidgets import QApplication

from ticketing.bootstrap import build_context
from ticketing.demo_data import seed_demo
from ticketing.ui.app import Application
from ticketing.ui.styles import APP_STYLE


def main(argv: list[str] | None = None) -> int:
    """启动桌面应用，返回进程退出码。"""
    parser = argparse.ArgumentParser(prog="maotuan-ticketing", description="猫团票务")
    parser.add_argument("--db", help="指定数据库文件；默认放在用户数据目录")
    parser.add_argument(
        "--seed-demo", action="store_true", help="写入演示数据后启动，便于验收与截图"
    )
    args, qt_args = parser.parse_known_args(argv)

    context = build_context(args.db)
    if args.seed_demo:
        seed_demo(context)

    app = QApplication([sys.argv[0], *qt_args])
    app.setApplicationName("猫团票务")
    app.setApplicationDisplayName("猫团票务")
    app.setStyleSheet(APP_STYLE)
    return Application(context).run()


if __name__ == "__main__":
    raise SystemExit(main())
