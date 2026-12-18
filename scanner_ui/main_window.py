"""Главное окно терминала InverScan: сборка страниц, статус-бар, горячие клавиши, темы и автообновление."""

import atexit
import random
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

import audio_engine
import core_engine
from scanner_ui.constants import APP_VERSION, DEPARTMENTS
from scanner_ui.home_page import HomePageMixin
from scanner_ui.scan_actions import ScanActionsMixin
from scanner_ui.session_page import SessionPageMixin
from scanner_ui.themes import APP_QSS, DARK_QSS
from scanner_ui.workers import TaskWorker
from ui_icons import apply_fusion_palette, make_icon
from updater import MandatoryUpdateDialog, UpdateCheckWorker


class InverScanWindow(
    HomePageMixin,
    SessionPageMixin,
    ScanActionsMixin,
    QMainWindow,
):
    def __init__(self, on_release_single_instance: Optional[Callable[[], None]] = None) -> None:
        super().__init__()
        self.setWindowTitle(f"InverScan v{APP_VERSION}")
        self.resize(1320, 800)
        self.setMinimumSize(820, 520)

        icon_path = core_engine.BUNDLE_DIR / "assets" / "inverscan.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._on_release_single_instance = on_release_single_instance
        self._update_check_worker: Optional[UpdateCheckWorker] = None
        self.audio = audio_engine.get_audio()
        self.current_session: Optional[dict] = None
        self._undo_stack: List[dict] = []
        self.meta: dict = {}
        self.selected_dept: str = DEPARTMENTS[0]
        self.selected_zone: str = "ZAL"
        self.selected_letter: str = "A"
        self.taken_letters_map: Dict[str, str] = {}
        self._workers: List[QThread] = []
        self._sync_in_progress: bool = False
        self._live_sync_in_progress: bool = False
        self._current_admin_msg_id: int = 0
        self._last_dismissed_msg_id: int = 0
        self._force_uploading: bool = False
        self._last_scan_ts: float = 0.0
        self._synced_session_id: Optional[str] = None
        self._synced_item_sigs: Dict[int, Tuple[float, str, str]] = {}
        self._exiting_synced: bool = False
        self._kpi_total_qty: float = 0.0
        self._kpi_rows: int = 0
        self._kpi_unk: int = 0
        self._kpi_total_lsp: float = 0.0
        self._kpi_unk_warn: bool = False
        self._seen_locs: set = set()
        self._seen_depts: set = set()

        self._build_ui()
        self._bind_shortcuts()

        # Инициализация локальной БД и мгновенный старт (<0.3 сек)
        core_engine.init_db()
        self._reload_meta_ui()

        # Тихая живая авто-синхронизация при запуске и каждые 10 секунд (Keep-Alive, ~0% CPU)
        QTimer.singleShot(300, lambda: self._run_silent_sync(timeout_version=65))
        self._sync_timer = QTimer(self)
        self._sync_timer.setTimerType(Qt.TimerType.CoarseTimer)
        self._sync_timer.setInterval(random.randint(10_000, 13_000))
        self._sync_timer.timeout.connect(lambda: self._run_silent_sync(timeout_version=8))
        self._sync_timer.timeout.connect(self._run_live_heartbeat)

        # Умная пакетная синхронизация через 3-5 сек после скана (экономия CPU и батареи)
        self._smart_sync_timer = QTimer(self)
        self._smart_sync_timer.setSingleShot(True)
        self._smart_sync_timer.setTimerType(Qt.TimerType.CoarseTimer)
        self._smart_sync_timer.timeout.connect(self._run_live_heartbeat)
        self._dark_mode = bool(core_engine.load_ui_prefs().get("dark_mode", False))
        self._apply_theme(self._dark_mode)
        self._sync_timer.start()
        # Проверка обязательного облачного обновления при запуске
        QTimer.singleShot(250, self._check_cloud_update)

    def _check_cloud_update(self) -> None:
        cfg = core_engine.load_config()
        upload_url = str(cfg.get("cloud_upload_url") or "").strip()
        if not upload_url:
            return
        base_url = upload_url.rsplit("/api/", 1)[0]
        w = UpdateCheckWorker(base_url, "child", APP_VERSION, timeout=5, parent=self)
        self._update_check_worker = w

        def _on_avail(manifest: dict) -> None:
            self._sync_timer.stop()
            self._smart_sync_timer.stop()
            dlg = MandatoryUpdateDialog(
                parent=self,
                manifest=manifest,
                app_name="InverScan",
                app_kind="child",
                current_version=APP_VERSION,
                dark_mode=self._dark_mode,
                before_launch=self._on_release_single_instance,
            )
            dlg.exec()

        w.update_available.connect(_on_avail)
        w.finished.connect(w.deleteLater)
        w.start()

    # =========================================================================
    # UI Construction
    # =========================================================================
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("CentralRoot")
        self.setCentralWidget(root)
        main_lay = QVBoxLayout(root)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        self._sidebar_collapsed = False

        # Non-blocking Alert Banner
        self.alert_frame = QFrame()
        self.alert_frame.setObjectName("AlertBanner")
        self.alert_frame.setProperty("level", "info")
        self.alert_frame.setVisible(False)
        a_lay = QHBoxLayout(self.alert_frame)
        a_lay.setContentsMargins(14, 6, 12, 6)
        self.lbl_alert = QLabel("")
        self.lbl_alert.setWordWrap(True)
        self.btn_close_alert = QPushButton()
        self.btn_close_alert.setObjectName("IconBtn")
        self.btn_close_alert.setFixedSize(24, 24)
        self.btn_close_alert.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close_alert.setToolTip("Закрыть уведомление")
        self.btn_close_alert.clicked.connect(lambda: self.alert_frame.setVisible(False))
        a_lay.addWidget(self.lbl_alert, 1)
        a_lay.addWidget(self.btn_close_alert)
        main_lay.addWidget(self.alert_frame)

        # Pages Stack (0 = Modern Home / Start Page, 1 = Sidebar Scanning Session)
        self.stack = QStackedWidget()
        main_lay.addWidget(self.stack, 1)

        self.page_home = self._build_home_page()
        self.page_session = self._build_session_page()
        self.stack.addWidget(self.page_home)
        self.stack.addWidget(self.page_session)

        # Classic Windows Status Bar
        sbar = QFrame()
        sbar.setObjectName("WinStatusBar")
        sbar.setFixedHeight(25)
        sb_lay = QHBoxLayout(sbar)
        sb_lay.setContentsMargins(6, 0, 8, 0)
        sb_lay.setSpacing(0)

        self.lbl_win_status = QLabel("Готов к работе")
        self.lbl_win_status.setObjectName("StatusPane")
        sep1 = QFrame()
        sep1.setObjectName("StatusSep")
        sep1.setFixedHeight(15)
        self.lbl_win_session = QLabel("Сеанс не открыт")
        self.lbl_win_session.setObjectName("StatusPane")
        sep2 = QFrame()
        sep2.setObjectName("StatusSep")
        sep2.setFixedHeight(15)
        self.lbl_win_ver = QLabel(f"InverScan v{APP_VERSION}")
        self.lbl_win_ver.setObjectName("StatusPane")

        sb_lay.addWidget(self.lbl_win_status, 1)
        sb_lay.addWidget(sep1)
        sb_lay.addWidget(self.lbl_win_session)
        sb_lay.addWidget(sep2)
        sb_lay.addWidget(self.lbl_win_ver)
        main_lay.addWidget(sbar)

    def _bind_shortcuts(self) -> None:
        sc_f2 = QShortcut(QKeySequence(Qt.Key.Key_F2), self)
        sc_f2.activated.connect(self._on_shortcut_f2)

        sc_ctrl_f = QShortcut(QKeySequence("Ctrl+F"), self)
        sc_ctrl_f.activated.connect(self._on_shortcut_search)

        sc_esc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        sc_esc.activated.connect(self._unlock_and_focus_barcode)

        sc_undo = QShortcut(QKeySequence("Ctrl+Z"), self)
        sc_undo.activated.connect(self._on_undo)

    # =========================================================================
    # Helpers: Alerts & Background Workers
    # =========================================================================
    def _show_alert(self, msg: str, level: str = "info", auto_hide_ms: int = 7000) -> None:
        self.lbl_alert.setText(msg)
        self.alert_frame.setProperty("level", level)
        self.alert_frame.style().unpolish(self.alert_frame)
        self.alert_frame.style().polish(self.alert_frame)
        self.alert_frame.setVisible(True)
        if auto_hide_ms > 0:
            QTimer.singleShot(auto_hide_ms, lambda m=msg: self._hide_alert_if_same(m))

    def _hide_alert_if_same(self, msg: str) -> None:
        if self.lbl_alert.text() == msg:
            self.alert_frame.setVisible(False)

    def _adapt_status_color(self, color: str) -> str:
        if not getattr(self, "_dark_mode", False):
            return color
        dark_map = {
            "#334155": "#CBD5E1",
            "#475569": "#CBD5E1",
            "#555555": "#CBD5E1",
            "#64748B": "#94A3B8",
            "#15803D": "#4ADE80",
            "#107C41": "#4ADE80",
            "#1D4ED8": "#38BDF8",
            "#005A9E": "#38BDF8",
            "#0284C7": "#38BDF8",
            "#B91C1C": "#F87171",
            "#DC2626": "#F87171",
            "#92400E": "#FBBF24",
            "#B45309": "#FBBF24",
        }
        return dark_map.get(color.upper(), color)

    def _set_scan_status(self, msg: str, color: str = "#334155") -> None:
        self._last_scan_status_color = color
        eff_col = self._adapt_status_color(color)
        self.lbl_scan_status.setText(msg)
        self.lbl_scan_status.setStyleSheet(f"color: {eff_col}; font-size: 8.5pt; font-weight: 600; background: transparent;")
        if hasattr(self, "lbl_win_status"):
            self.lbl_win_status.setText(msg)

    def _start_worker(self, fn: Callable[..., Any], on_ok: Callable[[Any], None], on_err: Optional[Callable[[str], None]] = None, *args: Any, **kwargs: Any) -> TaskWorker:
        w = TaskWorker(fn, *args, **kwargs)
        self._workers.append(w)

        def _cleanup() -> None:
            if w in self._workers:
                self._workers.remove(w)
            w.deleteLater()

        w.finished_ok.connect(on_ok)
        if on_err:
            w.finished_err.connect(on_err)
        w.finished.connect(_cleanup)
        w.start()
        return w

    def _toggle_dark_mode(self) -> None:
        self._dark_mode = not self._dark_mode
        prefs = core_engine.load_ui_prefs()
        prefs["dark_mode"] = self._dark_mode
        core_engine.save_ui_prefs(prefs)
        self._apply_theme(self._dark_mode)

    def _apply_theme(self, dark: bool) -> None:
        app = QApplication.instance()
        if app is not None:
            apply_fusion_palette(app, dark, accent_mode="child")
            app.setStyleSheet(DARK_QSS if dark else APP_QSS)
        self.scan_model.set_dark_mode(dark)
        self.table_view.filter_header.set_dark_mode(dark)
        self.live_banner.set_dark_mode(dark)
        if hasattr(self, "date_edit") and hasattr(self.date_edit, "set_dark_mode"):
            self.date_edit.set_dark_mode(dark)
        if hasattr(self, "btn_close_alert"):
            self.btn_close_alert.setIcon(make_icon("x_close", "#CBD5E1" if dark else "#475569", 13))
        if hasattr(self, "lbl_scan_status"):
            col = getattr(self, "_last_scan_status_color", "#334155")
            eff = self._adapt_status_color(col)
            self.lbl_scan_status.setStyleSheet(f"color: {eff}; font-size: 8.5pt; font-weight: 600; background: transparent;")
        self._refresh_sidebar_icons()
        if hasattr(self, "_refresh_home_icons"):
            self._refresh_home_icons()
        self._update_live_banner(animate=False)

    def activate_from_second_instance(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.showMaximized()
        self.raise_()
        self.activateWindow()
        if self.current_session and self.stack.currentWidget() == self.page_session:
            self._unlock_and_focus_barcode()

    def _show_about_dialog(self) -> None:
        from scanner_ui.about_dialog import AboutDialog

        AboutDialog(self, dark=self._dark_mode).exec()
        if self.stack.currentWidget() is self.page_session:
            self.inp_barcode.setFocus()

    def closeEvent(self, event) -> None:
        # Тихое автосохранение активного сеанса перед закрытием окна
        if self.current_session and not self._exiting_synced:
            self._exiting_synced = True
            try:
                core_engine.finish_session(self.current_session["session_id"])
                atexit.unregister(core_engine.sync_active_on_exit)
            except Exception:
                pass
        event.accept()
