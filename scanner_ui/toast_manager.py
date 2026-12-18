"""
toast_manager.py — Bottom-Right Corporate Toast Notification System (PySide6).
- Square/rectangular floating cards anchored in the bottom-right corner above the Win32 status bar
- Top-right X close button
- Auto-dismissing toasts stay 10 seconds at 100% opacity, then fade smoothly and vanish at 40% opacity
- Persistent toasts (e.g. offline warning during scanning) stay visible with a warning border until dismissed
- Never steals keyboard focus from barcode input or active tables
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui_icons import make_icon


class ToastCard(QFrame):
    closed = Signal(object)

    def __init__(
        self,
        parent: QWidget,
        message: str,
        level: str = "info",
        title: str = "",
        hold_ms: int = 10_000,
        persistent: bool = False,
        dark_mode: bool = False,
        key: Optional[str] = None,
        on_close: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("ToastCard")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedWidth(292)
        self.setMinimumHeight(80)

        self.toast_key = key
        self._level = level or "info"
        self._persistent = bool(persistent)
        self._dark = bool(dark_mode)
        self._on_close_cb = on_close
        self._closing = False

        # Opacity effect for smooth fade-out ending instantaneously at 40% (0.40)
        self._opacity_eff = QGraphicsOpacityEffect(self)
        self._opacity_eff.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity_eff)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 10, 12)
        root.setSpacing(5)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        hdr.setSpacing(6)

        self._lbl_icon = QLabel()
        self._lbl_icon.setFixedSize(16, 16)
        self._lbl_icon.setStyleSheet("background: transparent; border: none;")

        default_titles = {
            "info": "Уведомление",
            "success": "Выполнено",
            "warning": "Предупреждение",
            "danger": "Внимание",
        }
        self._lbl_title = QLabel(title or default_titles.get(self._level, "Уведомление"))
        self._lbl_title.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._btn_close = QPushButton()
        self._btn_close.setObjectName("ToastCloseBtn")
        self._btn_close.setFixedSize(22, 22)
        self._btn_close.setIconSize(QSize(13, 13))
        self._btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_close.setToolTip("Закрыть")
        self._btn_close.clicked.connect(self.dismiss_now)

        hdr.addWidget(self._lbl_icon)
        hdr.addWidget(self._lbl_title, 1)
        hdr.addWidget(self._btn_close)

        self._lbl_msg = QLabel(message)
        self._lbl_msg.setWordWrap(True)
        self._lbl_msg.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        root.addLayout(hdr)
        root.addWidget(self._lbl_msg)

        self.apply_theme(self._dark)
        self.adjustSize()

        # Hold timer (10s) -> Fade animation (1.0 -> 0.40, vanish immediately at 40%)
        self._hold_timer = QTimer(self)
        self._hold_timer.setSingleShot(True)
        self._hold_timer.timeout.connect(self._start_fade_out)

        self._fade_anim = QVariantAnimation(self)
        self._fade_anim.setDuration(1400)
        self._fade_anim.setStartValue(1.0)
        self._fade_anim.setEndValue(0.38)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._fade_anim.valueChanged.connect(self._on_fade_step)
        self._fade_anim.finished.connect(self._finish_close)

        if not self._persistent and hold_ms > 0:
            self._hold_timer.start(int(hold_ms))

    def set_message(self, message: str, title: Optional[str] = None) -> None:
        self._lbl_msg.setText(message)
        if title is not None:
            self._lbl_title.setText(title)
        self.adjustSize()

    def restart_timer(self, hold_ms: int = 10_000) -> None:
        if self._persistent or self._closing:
            return
        self._fade_anim.stop()
        self._opacity_eff.setOpacity(1.0)
        self._hold_timer.start(int(hold_ms))

    def apply_theme(self, dark: bool) -> None:
        self._dark = bool(dark)
        lvl = self._level

        if dark:
            bg = "#1F232B"
            fg_msg = "#E5E7EB"
            close_col = "#9CA3AF"
            palette = {
                "info": ("#0EA5E9", "#38BDF8", "info"),
                "success": ("#16A34A", "#4ADE80", "check_circle"),
                "warning": ("#F59E0B", "#FBBF24", "alert_triangle"),
                "danger": ("#EF4444", "#F87171", "alert_triangle"),
            }
        else:
            bg = "#FFFFFF"
            fg_msg = "#1F2937"
            close_col = "#6B7280"
            palette = {
                "info": ("#0284C7", "#0369A1", "info"),
                "success": ("#16A34A", "#15803D", "check_circle"),
                "warning": ("#D97706", "#B45309", "alert_triangle"),
                "danger": ("#DC2626", "#B91C1C", "alert_triangle"),
            }

        border_col, accent_col, ic_name = palette.get(lvl, palette["info"])
        # Prominent warning/danger border; sleek corporate border on info/success
        bd_w = 2 if (lvl == "warning" or self._persistent) else 1

        self.setStyleSheet(
            f"QFrame#ToastCard {{"
            f"  background-color: {bg};"
            f"  border: {bd_w}px solid {border_col};"
            f"  border-left: 4px solid {border_col};"
            f"  border-radius: 4px;"
            f"}}"
            f"QPushButton#ToastCloseBtn {{"
            f"  background: transparent; border: none; border-radius: 3px; padding: 0; min-height: 0;"
            f"}}"
            f"QPushButton#ToastCloseBtn:hover {{"
            f"  background: {'#2E3440' if dark else '#F3F4F6'};"
            f"}}"
        )
        self._lbl_icon.setPixmap(make_icon(ic_name, accent_col, 15).pixmap(15, 15))
        self._lbl_title.setStyleSheet(
            f"color: {accent_col}; font-size: 9pt; font-weight: 700; background: transparent; border: none;"
        )
        self._lbl_msg.setStyleSheet(
            f"color: {fg_msg}; font-size: 8.8pt; font-weight: 500; background: transparent; border: none;"
        )
        self._btn_close.setIcon(make_icon("x_close", close_col, 13))

    def _start_fade_out(self) -> None:
        if self._closing or self._persistent:
            return
        self._fade_anim.start()

    def _on_fade_step(self, val) -> None:
        if self._closing:
            return
        try:
            op = float(val)
        except Exception:
            op = 0.0
        # Vanish completely the instant opacity reaches 40% (0.40)
        if op <= 0.405:
            self._fade_anim.stop()
            self._finish_close()
            return
        self._opacity_eff.setOpacity(op)

    def dismiss_now(self) -> None:
        if self._closing:
            return
        self._hold_timer.stop()
        self._fade_anim.stop()
        if self._on_close_cb is not None:
            cb = self._on_close_cb
            self._on_close_cb = None
            try:
                cb()
            except Exception:
                pass
        self._finish_close()

    def _finish_close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._hold_timer.stop()
        self._fade_anim.stop()
        self.hide()
        self.closed.emit(self)
        self.deleteLater()


class ToastManager(QObject):
    """Manages stacked bottom-right corporate ToastCards inside a QMainWindow."""

    def __init__(self, host_window: QWidget) -> None:
        super().__init__(host_window)
        self._host = host_window
        self._dark = False
        self._toasts: List[ToastCard] = []
        self._by_key: Dict[str, ToastCard] = {}
        self._host.installEventFilter(self)

    def set_dark_mode(self, dark: bool) -> None:
        self._dark = bool(dark)
        for t in list(self._toasts):
            t.apply_theme(self._dark)

    def show_toast(
        self,
        message: str,
        level: str = "info",
        title: str = "",
        hold_ms: int = 10_000,
        persistent: bool = False,
        key: Optional[str] = None,
        on_close: Optional[Callable[[], None]] = None,
    ) -> ToastCard:
        if key and key in self._by_key:
            existing = self._by_key[key]
            existing.set_message(message, title or None)
            if not persistent:
                existing.restart_timer(hold_ms)
            self._reposition()
            existing.raise_()
            return existing

        # Cap simultaneous auto-toasts to avoid clutter
        auto_toasts = [t for t in self._toasts if not t._persistent]
        while len(auto_toasts) >= 4:
            oldest = auto_toasts.pop(0)
            oldest.dismiss_now()

        card = ToastCard(
            parent=self._host,
            message=message,
            level=level,
            title=title,
            hold_ms=hold_ms,
            persistent=persistent,
            dark_mode=self._dark,
            key=key,
            on_close=on_close,
        )
        card.closed.connect(self._on_toast_closed)
        self._toasts.append(card)
        if key:
            self._by_key[key] = card
        card.show()
        card.raise_()
        self._reposition()
        return card

    def dismiss_key(self, key: str) -> None:
        card = self._by_key.pop(key, None)
        if card is not None:
            card.dismiss_now()

    def clear_all(self) -> None:
        for t in list(self._toasts):
            t.dismiss_now()

    def _on_toast_closed(self, card: ToastCard) -> None:
        if card in self._toasts:
            self._toasts.remove(card)
        if card.toast_key and self._by_key.get(card.toast_key) is card:
            self._by_key.pop(card.toast_key, None)
        self._reposition()

    def _reposition(self) -> None:
        if not self._host:
            return
        margin_r = 16
        margin_b = 34  # cleanly above the 25px WinStatusBar
        gap = 8
        host_w = self._host.width()
        host_h = self._host.height()

        y_cursor = host_h - margin_b
        # Stack newest at the bottom, older rising upward
        for card in reversed(self._toasts):
            if not card.isVisible():
                continue
            card.adjustSize()
            cw = card.width()
            ch = max(80, card.sizeHint().height())
            card.setFixedHeight(ch)
            x = max(12, host_w - cw - margin_r)
            y = max(12, y_cursor - ch)
            card.move(x, y)
            card.raise_()
            y_cursor = y - gap

    def eventFilter(self, obj, event) -> bool:
        if obj is self._host and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._reposition()
        return super().eventFilter(obj, event)
