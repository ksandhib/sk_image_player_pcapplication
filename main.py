"""Entry point for SKI App (SK Image App)."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QSplashScreen

from ski_app.app_info import APP_ID, APP_NAME, APP_VERSION, get_branding_dir
from ski_app.config.settings import SettingsManager
from ski_app.core.single_instance import SingleInstanceBridge
from ski_app.ui.main_window import MainWindow
from ski_app.ui.theme import load_app_icon


def main() -> int:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(load_app_icon())

    cli_paths = [arg for arg in sys.argv[1:] if arg.strip()]

    bridge = SingleInstanceBridge()
    if bridge.try_send_to_existing(cli_paths):
        return 0
    bridge.start_server()

    splash: QSplashScreen | None = None
    splash_img = get_branding_dir() / "splash.png"
    if not cli_paths and splash_img.exists():
        pm = QPixmap(str(splash_img))
        if not pm.isNull():
            splash = QSplashScreen(pm, Qt.WindowType.WindowStaysOnTopHint)
            splash.show()
            app.processEvents()

    settings = SettingsManager()
    window = MainWindow(settings)

    def _on_external_files(paths: list[str]) -> None:
        if window.isMinimized():
            window.showNormal()
        window.raise_()
        window.activateWindow()
        if paths:
            window.open_paths(paths)

    bridge.files_received.connect(_on_external_files)

    window.show()
    if splash is not None:
        QTimer.singleShot(400, splash.close)

    if cli_paths:
        QTimer.singleShot(40, lambda: window.open_paths(cli_paths))

    rc = app.exec()
    bridge.stop()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
