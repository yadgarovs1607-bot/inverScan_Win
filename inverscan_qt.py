"""
InverScan — Точка входа (Windows Desktop Scanner Terminal).
Интерфейс и модули структурированы внутри пакета `scanner_ui/`.
"""

import sys

from PySide6.QtCore import Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

import core_engine
from scanner_ui.constants import APP_VERSION, SINGLE_INSTANCE_KEY
from scanner_ui.main_window import InverScanWindow
from scanner_ui.themes import APP_QSS, DARK_QSS


def main() -> None:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("InverScan")
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")

    probe = QLocalSocket()
    probe.connectToServer(SINGLE_INSTANCE_KEY)
    if probe.waitForConnected(250):
        probe.write(b"ACTIVATE")
        probe.flush()
        probe.waitForBytesWritten(250)
        probe.disconnectFromServer()
        sys.exit(0)

    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    ipc_server = QLocalServer()
    ipc_server.listen(SINGLE_INSTANCE_KEY)

    dark_init = bool(core_engine.load_ui_prefs().get("dark_mode", False))
    app.setStyleSheet(DARK_QSS if dark_init else APP_QSS)

    def _release_ipc() -> None:
        try:
            ipc_server.close()
            QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
        except Exception:
            pass

    win = InverScanWindow(on_release_single_instance=_release_ipc)

    def _on_second_instance() -> None:
        while ipc_server.hasPendingConnections():
            conn = ipc_server.nextPendingConnection()
            if conn:
                conn.waitForReadyRead(100)
                conn.readAll()
                conn.close()
                conn.deleteLater()
        win.activate_from_second_instance()

    ipc_server.newConnection.connect(_on_second_instance)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
