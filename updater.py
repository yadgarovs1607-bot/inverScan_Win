"""
InverScan Platform — Hybrid Cloud Auto-Updater (v1.0.1+)
Shared across InverScan (Child) and InverScan Control (Admin).

Protocol:
  GET {cloud_base_url}/api/app-update?app=child|admin
  JSON:
    {
      "status": "ok",
      "app": "child" | "admin",
      "version": "1.0.2",
      "download_url": "https://github.com/.../InverScan_Setup.exe",
      "sha256": "<optional 64-hex sha256>",
      "notes": "<optional changelog text>"
    }

Behavior:
  - Runs at app startup with a short timeout; silently skips if offline.
  - When a newer version is published, opens a mandatory unclosable Win32-style
    modal dialog blocking session start / branch control until update completes.
  - Downloads installer to %TEMP% with live progress, verifies SHA-256 (if set),
    releases single-instance lock via callback, launches Inno Setup silently
    with auto-relaunch, and terminates current process cleanly.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Optional, Tuple

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)


def parse_version(ver: str) -> Tuple[int, ...]:
    nums = [int(x) for x in re.findall(r"\d+", str(ver or ""))]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:4])


def is_newer_version(remote_ver: str, current_ver: str) -> bool:
    r = str(remote_ver or "").strip()
    c = str(current_ver or "").strip()
    if not r:
        return False
    return parse_version(r) > parse_version(c)


def fetch_update_manifest(
    cloud_base_url: str,
    app_kind: str,
    current_version: str,
    timeout: int = 5,
) -> Optional[dict]:
    """Checks Render backend for a newer release manifest. Returns dict or None."""
    base = str(cloud_base_url or "").strip().rstrip("/")
    if not base:
        return None
    if "/api/" in base:
        base = base.rsplit("/api/", 1)[0]
    qs = urllib.parse.urlencode({"app": app_kind, "current": current_version})
    url = f"{base}/api/app-update?{qs}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": f"InverScanUpdater/{current_version}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None

    if not isinstance(data, dict):
        return None
    remote_ver = str(data.get("version") or "").strip()
    dl_url = str(data.get("download_url") or "").strip()
    if not remote_ver or not dl_url.startswith(("http://", "https://")):
        return None
    if not is_newer_version(remote_ver, current_version):
        return None

    return {
        "app": str(data.get("app") or app_kind),
        "version": remote_ver,
        "download_url": dl_url,
        "sha256": str(data.get("sha256") or "").strip().lower(),
        "notes": str(data.get("notes") or "").strip(),
    }


class UpdateCheckWorker(QThread):
    update_available = Signal(dict)
    no_update = Signal()

    def __init__(
        self,
        cloud_base_url: str,
        app_kind: str,
        current_version: str,
        timeout: int = 5,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._base_url = cloud_base_url
        self._app_kind = app_kind
        self._current_version = current_version
        self._timeout = timeout

    def run(self) -> None:
        manifest = fetch_update_manifest(
            self._base_url,
            self._app_kind,
            self._current_version,
            timeout=self._timeout,
        )
        if manifest:
            self.update_available.emit(manifest)
        else:
            self.no_update.emit()


class UpdateDownloadWorker(QThread):
    progress = Signal(int, int)  # downloaded_bytes, total_bytes
    stage_changed = Signal(str)
    finished_ok = Signal(str)  # path to verified setup exe
    failed = Signal(str)

    def __init__(self, manifest: dict, app_kind: str, parent=None) -> None:
        super().__init__(parent)
        self._manifest = dict(manifest)
        self._app_kind = app_kind

    def run(self) -> None:
        url = str(self._manifest.get("download_url") or "").strip()
        expected_sha = str(self._manifest.get("sha256") or "").strip().lower()
        ver_safe = re.sub(r"[^0-9A-Za-z._-]+", "_", str(self._manifest.get("version") or "new"))

        upd_dir = Path(tempfile.gettempdir()) / "InverScanUpdates"
        upd_dir.mkdir(parents=True, exist_ok=True)
        fname = f"InverScanControl_Setup_{ver_safe}.exe" if self._app_kind == "admin" else f"InverScan_Setup_{ver_safe}.exe"
        target_path = upd_dir / fname
        part_path = upd_dir / (fname + ".part")

        try:
            self.stage_changed.emit("Подключение к серверу обновлений...")
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "InverScanUpdater/1.0.3"},
                method="GET",
            )
            hasher = hashlib.sha256()
            downloaded = 0
            with urllib.request.urlopen(req, timeout=45) as resp:
                total_str = resp.headers.get("Content-Length") or "0"
                total = int(total_str) if total_str.isdigit() else 0
                self.stage_changed.emit("Загрузка обновления...")
                with open(part_path, "wb") as out_f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out_f.write(chunk)
                        hasher.update(chunk)
                        downloaded += len(chunk)
                        self.progress.emit(downloaded, total)

            if downloaded < 100_000:
                raise RuntimeError("Скачанный файл повреждён или имеет слишком малый размер.")

            if expected_sha:
                self.stage_changed.emit("Проверка целостности файла (SHA-256)...")
                actual_sha = hasher.hexdigest().lower()
                if actual_sha != expected_sha:
                    try:
                        part_path.unlink(missing_ok=True)
                    except Exception:
                        pass
                    raise RuntimeError("Ошибка проверки целостности файла (SHA-256 не совпадает).")

            if target_path.exists():
                try:
                    target_path.unlink()
                except Exception:
                    pass
            part_path.replace(target_path)
            self.stage_changed.emit("Запуск установки...")
            self.finished_ok.emit(str(target_path))
        except Exception as exc:
            try:
                part_path.unlink(missing_ok=True)
            except Exception:
                pass
            self.failed.emit(str(exc))


_WIN32_LIGHT_QSS = """
QDialog {
    background: #F0F0F0;
    color: #1F1F1F;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9pt;
}
QFrame#UpdateCard {
    background: #FFFFFF;
    border: 1px solid #C8C8C8;
    border-radius: 2px;
}
QLabel#UpdTitle {
    color: #111827;
    font-size: 11pt;
    font-weight: 700;
}
QLabel#UpdSub {
    color: #4B5563;
    font-size: 9pt;
}
QLabel#UpdStatus {
    color: #1F2937;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#UpdNotes {
    background: #F8FAFC;
    color: #334155;
    border: 1px solid #D1D5DB;
    border-radius: 2px;
    padding: 6px 8px;
    font-size: 8.5pt;
}
QProgressBar {
    background: #E5E7EB;
    border: 1px solid #B8B8B8;
    border-radius: 2px;
    text-align: center;
    height: 18px;
    color: #111827;
    font-weight: 600;
    font-size: 8.5pt;
}
QProgressBar::chunk {
    background: #005A9E;
}
QPushButton {
    background: #E1E1E1;
    color: #1F1F1F;
    border: 1px solid #ADADAD;
    border-radius: 2px;
    padding: 5px 14px;
    min-height: 26px;
    font-weight: 600;
}
QPushButton:hover {
    background: #E5F1FB;
    border-color: #0078D7;
}
QPushButton#PrimaryBtn {
    background: #005A9E;
    color: #FFFFFF;
    border: 1px solid #004578;
}
QPushButton#PrimaryBtn:hover {
    background: #006CBE;
}
"""

_WIN32_DARK_QSS = """
QDialog {
    background: #1E1E1E;
    color: #E5E7EB;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9pt;
}
QFrame#UpdateCard {
    background: #252526;
    border: 1px solid #3E3E42;
    border-radius: 2px;
}
QLabel#UpdTitle {
    color: #F3F4F6;
    font-size: 11pt;
    font-weight: 700;
}
QLabel#UpdSub {
    color: #9CA3AF;
    font-size: 9pt;
}
QLabel#UpdStatus {
    color: #D1D5DB;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#UpdNotes {
    background: #1B1B1C;
    color: #CBD5E1;
    border: 1px solid #3E3E42;
    border-radius: 2px;
    padding: 6px 8px;
    font-size: 8.5pt;
}
QProgressBar {
    background: #1B1B1C;
    border: 1px solid #4B5563;
    border-radius: 2px;
    text-align: center;
    height: 18px;
    color: #F9FAFB;
    font-weight: 600;
    font-size: 8.5pt;
}
QProgressBar::chunk {
    background: #0E639C;
}
QPushButton {
    background: #333337;
    color: #E5E7EB;
    border: 1px solid #4D4D52;
    border-radius: 2px;
    padding: 5px 14px;
    min-height: 26px;
    font-weight: 600;
}
QPushButton:hover {
    background: #3E3E42;
    border-color: #0E639C;
}
QPushButton#PrimaryBtn {
    background: #0E639C;
    color: #FFFFFF;
    border: 1px solid #1177BB;
}
QPushButton#PrimaryBtn:hover {
    background: #1177BB;
}
"""


class MandatoryUpdateDialog(QDialog):
    """
    Unclosable modal dialog displayed on startup when a newer version is available.
    Prevents starting a session or opening branch control until update is installed.
    """

    def __init__(
        self,
        parent,
        manifest: dict,
        app_name: str,
        app_kind: str,
        current_version: str,
        dark_mode: bool = False,
        before_launch: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self._manifest = dict(manifest)
        self._app_name = app_name
        self._app_kind = app_kind
        self._current_version = current_version
        self._before_launch = before_launch
        self._allow_close = False
        self._worker: Optional[UpdateDownloadWorker] = None

        self.setWindowTitle(f"Обновление {app_name}")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.CustomizeWindowHint
            | Qt.WindowType.WindowTitleHint
        )
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setFixedWidth(470)
        self.setStyleSheet(_WIN32_DARK_QSS if dark_mode else _WIN32_LIGHT_QSS)

        ver = self._manifest.get("version", "")
        notes = self._manifest.get("notes", "")

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        card = QFrame()
        card.setObjectName("UpdateCard")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(16, 14, 16, 14)
        c_lay.setSpacing(8)

        lbl_title = QLabel(f"Пожалуйста, подождите — программа обновляется (v{ver})")
        lbl_title.setObjectName("UpdTitle")
        lbl_title.setWordWrap(True)

        lbl_sub = QLabel(
            f"Текущая версия: v{current_version}  →  Новая версия: v{ver}\n"
            f"До завершения обновления запуск сеанса и работа с программой заблокированы. "
            f"После установки {app_name} перезапустится автоматически."
        )
        lbl_sub.setObjectName("UpdSub")
        lbl_sub.setWordWrap(True)

        c_lay.addWidget(lbl_title)
        c_lay.addWidget(lbl_sub)

        if notes:
            lbl_notes = QLabel(notes)
            lbl_notes.setObjectName("UpdNotes")
            lbl_notes.setWordWrap(True)
            c_lay.addWidget(lbl_notes)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # indeterminate until Content-Length arrives
        c_lay.addSpacing(4)
        c_lay.addWidget(self.progress)

        self.lbl_status = QLabel("Подключение к серверу обновлений...")
        self.lbl_status.setObjectName("UpdStatus")
        self.lbl_status.setWordWrap(True)
        c_lay.addWidget(self.lbl_status)

        root.addWidget(card)

        self.err_row = QFrame()
        self.err_row.setVisible(False)
        e_lay = QHBoxLayout(self.err_row)
        e_lay.setContentsMargins(0, 0, 0, 0)
        e_lay.setSpacing(8)
        e_lay.addStretch(1)

        self.btn_exit = QPushButton("Закрыть программу")
        self.btn_exit.clicked.connect(self._on_force_exit)
        self.btn_retry = QPushButton("Повторить загрузку")
        self.btn_retry.setObjectName("PrimaryBtn")
        self.btn_retry.clicked.connect(self._start_download)

        e_lay.addWidget(self.btn_exit)
        e_lay.addWidget(self.btn_retry)
        root.addWidget(self.err_row)

        QTimer.singleShot(120, self._start_download)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            event.ignore()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        if not self._allow_close:
            event.ignore()
            return
        super().closeEvent(event)

    def _start_download(self) -> None:
        self.err_row.setVisible(False)
        self.progress.setRange(0, 0)
        self.lbl_status.setStyleSheet("")
        self.lbl_status.setText("Подключение к серверу обновлений...")

        self._worker = UpdateDownloadWorker(self._manifest, self._app_kind, self)
        self._worker.stage_changed.connect(self.lbl_status.setText)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_downloaded)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_progress(self, done: int, total: int) -> None:
        mb_done = done / (1024 * 1024)
        if total > 0:
            pct = min(100, int((done * 100) / total))
            if self.progress.maximum() != 100:
                self.progress.setRange(0, 100)
            self.progress.setValue(pct)
            mb_tot = total / (1024 * 1024)
            self.lbl_status.setText(f"Загрузка: {mb_done:.1f} / {mb_tot:.1f} МБ ({pct}%)")
        else:
            self.lbl_status.setText(f"Загрузка: {mb_done:.1f} МБ...")

    def _on_failed(self, err: str) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.lbl_status.setStyleSheet("color: #DC2626; font-weight: 700;")
        self.lbl_status.setText(f"Ошибка обновления: {err}")
        self.err_row.setVisible(True)

    def _on_force_exit(self) -> None:
        self._allow_close = True
        self.reject()
        app = QApplication.instance()
        if app:
            app.quit()

    def _on_downloaded(self, installer_path: str) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self.lbl_status.setText("Запуск установки и перезапуск программы...")
        QApplication.processEvents()

        if self._before_launch:
            try:
                self._before_launch()
            except Exception:
                pass

        try:
            cmd = [
                installer_path,
                "/VERYSILENT",
                "/SUPPRESSMSGBOXES",
                "/NORESTART",
                "/CLOSEAPPLICATIONS",
                "/RESTARTAPPLICATIONS",
            ]
            creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen(cmd, close_fds=True, creationflags=creation_flags)
        except Exception as exc:
            self._on_failed(f"Не удалось запустить установщик: {exc}")
            return

        self._allow_close = True
        self.accept()
        app = QApplication.instance()
        if app:
            QTimer.singleShot(150, app.quit)
        QTimer.singleShot(1200, lambda: os._exit(0))
