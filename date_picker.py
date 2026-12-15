"""
date_picker.py — Modern, QSS-isolated Date Picker for PySide6 (InverScan Child).
Replaces QDateEdit + QCalendarWidget cleanly:
- Immune to global QTableView / QHeaderView / QDateEdit::drop-down QSS bugs
- Click anywhere on the field to open a crisp custom calendar popup
- Prev/Next month navigation, Today ("Сегодня") quick button, Russian month/weekday names
- Auto-adapts to Light & Dark themes safely (recursion-guarded)
- Drop-in API compatible with QDateEdit: date(), setDate(), setDisplayFormat(), setCalendarPopup()
"""

from __future__ import annotations

import time
from typing import Optional

from PySide6.QtCore import QDate, QEvent, QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

MONTHS_RU = [
    "",
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
]

WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def _detect_dark_mode(widget: Optional[QWidget]) -> bool:
    """Detect whether the host window is currently in Dark Mode."""
    w = widget
    while w is not None:
        if hasattr(w, "_dark_mode"):
            return bool(getattr(w, "_dark_mode"))
        w = w.parentWidget()
    app = QApplication.instance()
    if app is not None:
        return app.palette().window().color().lightness() < 128
    return False


class _CalendarIconLabel(QWidget):
    """Crisp vector calendar icon painted via QPainter (never disappears in Fusion/QSS)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(18, 18)
        self._color = QColor("#475569")

    def set_color(self, hex_color: str) -> None:
        self._color = QColor(hex_color)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(self._color, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        path = QPainterPath()
        path.addRoundedRect(QRectF(2.0, 3.5, 14.0, 12.5), 2.5, 2.5)
        p.drawPath(path)

        p.drawLine(6, 2, 6, 5)
        p.drawLine(12, 2, 12, 5)
        p.drawLine(2, 7, 16, 7)

        p.setBrush(self._color)
        p.setPen(Qt.PenStyle.NoPen)
        for dx in (5.5, 9.0, 12.5):
            p.drawEllipse(QRectF(dx - 0.9, 9.5, 1.8, 1.8))
            p.drawEllipse(QRectF(dx - 0.9, 12.6, 1.8, 1.8))
        p.end()


class ModernCalendarPopup(QFrame):
    """Frameless popup calendar completely isolated from global QTableView/QHeaderView QSS."""

    date_selected = Signal(QDate)
    popup_closed = Signal()

    def __init__(self, initial_date: QDate, dark_mode: bool = False, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("ModernCalendarPopup")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        self._selected: QDate = initial_date if initial_date.isValid() else QDate.currentDate()
        self._view_year: int = self._selected.year()
        self._view_month: int = self._selected.month()
        self._dark: bool = bool(dark_mode)
        self.setFixedWidth(284)

        bg = "#151E32" if self._dark else "#FFFFFF"
        border = "#334155" if self._dark else "#CBD5E1"
        fg = "#F8FAFC" if self._dark else "#0F172A"
        muted = "#94A3B8" if self._dark else "#64748B"
        other_fg = "#475569" if self._dark else "#CBD5E1"
        hover_bg = "#1E293B" if self._dark else "#F1F5F9"
        today_bd = "#10B981" if self._dark else "#059669"
        sel_bg = "#059669"
        wknd_fg = "#F87171" if self._dark else "#DC2626"

        self.setStyleSheet(
            f"""
            QFrame#ModernCalendarPopup {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 12px;
            }}
            QPushButton#CalNavBtn {{
                background: transparent;
                color: {fg};
                border: 1px solid transparent;
                border-radius: 7px;
                padding: 0px;
                font-size: 11pt;
                font-weight: 700;
            }}
            QPushButton#CalNavBtn:hover {{
                background-color: {hover_bg};
                border-color: {border};
            }}
            QPushButton#CalDayBtn {{
                background: transparent;
                color: {fg};
                border: 1px solid transparent;
                border-radius: 7px;
                padding: 0px;
                font-size: 9pt;
                font-weight: 600;
            }}
            QPushButton#CalDayBtn:hover {{
                background-color: {hover_bg};
            }}
            QPushButton#CalDayBtn[other="true"] {{
                color: {other_fg};
                font-weight: 400;
            }}
            QPushButton#CalDayBtn[weekend="true"] {{
                color: {wknd_fg};
            }}
            QPushButton#CalDayBtn[today="true"] {{
                border: 1.5px solid {today_bd};
                color: {today_bd};
                font-weight: 700;
            }}
            QPushButton#CalDayBtn[selected="true"] {{
                background-color: {sel_bg};
                border: 1px solid {sel_bg};
                color: #FFFFFF;
                font-weight: 700;
            }}
            QPushButton#CalTodayBtn {{
                background: transparent;
                color: {today_bd};
                border: 1px solid {border};
                border-radius: 7px;
                padding: 4px 12px;
                font-size: 8.5pt;
                font-weight: 700;
            }}
            QPushButton#CalTodayBtn:hover {{
                background-color: {hover_bg};
            }}
            """
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 10)
        lay.setSpacing(8)

        nav = QHBoxLayout()
        nav.setSpacing(4)

        btn_prev_y = QPushButton("«")
        btn_prev_y.setObjectName("CalNavBtn")
        btn_prev_y.setFixedSize(26, 28)
        btn_prev_y.setToolTip("Предыдущий год")
        btn_prev_y.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_prev_y.clicked.connect(lambda: self._shift_month(-12))

        btn_prev_m = QPushButton("‹")
        btn_prev_m.setObjectName("CalNavBtn")
        btn_prev_m.setFixedSize(26, 28)
        btn_prev_m.setToolTip("Предыдущий месяц")
        btn_prev_m.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_prev_m.clicked.connect(lambda: self._shift_month(-1))

        self.lbl_month_year = QLabel("")
        self.lbl_month_year.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_month_year.setStyleSheet(
            f"color: {fg}; font-size: 9.5pt; font-weight: 700; background: transparent; border: none;"
        )

        btn_next_m = QPushButton("›")
        btn_next_m.setObjectName("CalNavBtn")
        btn_next_m.setFixedSize(26, 28)
        btn_next_m.setToolTip("Следующий месяц")
        btn_next_m.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_next_m.clicked.connect(lambda: self._shift_month(1))

        btn_next_y = QPushButton("»")
        btn_next_y.setObjectName("CalNavBtn")
        btn_next_y.setFixedSize(26, 28)
        btn_next_y.setToolTip("Следующий год")
        btn_next_y.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_next_y.clicked.connect(lambda: self._shift_month(12))

        nav.addWidget(btn_prev_y)
        nav.addWidget(btn_prev_m)
        nav.addWidget(self.lbl_month_year, 1)
        nav.addWidget(btn_next_m)
        nav.addWidget(btn_next_y)
        lay.addLayout(nav)

        wk_grid = QGridLayout()
        wk_grid.setContentsMargins(0, 0, 0, 0)
        wk_grid.setHorizontalSpacing(4)
        wk_grid.setVerticalSpacing(0)
        for i, wname in enumerate(WEEKDAYS_RU):
            lbl = QLabel(wname)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col = wknd_fg if i >= 5 else muted
            lbl.setStyleSheet(f"color: {col}; font-size: 8pt; font-weight: 700; background: transparent; border: none;")
            lbl.setFixedHeight(20)
            wk_grid.addWidget(lbl, 0, i)
        lay.addLayout(wk_grid)

        self._day_btns: list[QPushButton] = []
        self._btn_dates: list[QDate] = [QDate.currentDate()] * 42
        day_grid = QGridLayout()
        day_grid.setContentsMargins(0, 0, 0, 0)
        day_grid.setHorizontalSpacing(4)
        day_grid.setVerticalSpacing(4)
        for idx in range(42):
            btn = QPushButton("")
            btn.setObjectName("CalDayBtn")
            btn.setFixedSize(33, 30)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, i=idx: self._on_day_clicked(i))
            self._day_btns.append(btn)
            day_grid.addWidget(btn, idx // 7, idx % 7)
        lay.addLayout(day_grid)

        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background-color: {border}; border: none;")
        lay.addWidget(div)

        foot = QHBoxLayout()
        foot.setContentsMargins(0, 2, 0, 0)
        btn_today = QPushButton("Сегодня")
        btn_today.setObjectName("CalTodayBtn")
        btn_today.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_today.clicked.connect(self._on_pick_today)
        foot.addStretch(1)
        foot.addWidget(btn_today)
        foot.addStretch(1)
        lay.addLayout(foot)

        self._render_month()

    def _shift_month(self, delta_months: int) -> None:
        d = QDate(self._view_year, self._view_month, 1).addMonths(delta_months)
        self._view_year = d.year()
        self._view_month = d.month()
        self._render_month()

    def _render_month(self) -> None:
        self.lbl_month_year.setText(f"{MONTHS_RU[self._view_month]} {self._view_year}")
        first_day = QDate(self._view_year, self._view_month, 1)
        start_offset = first_day.dayOfWeek() - 1
        grid_start = first_day.addDays(-start_offset)
        today = QDate.currentDate()

        for idx in range(42):
            d = grid_start.addDays(idx)
            self._btn_dates[idx] = d
            btn = self._day_btns[idx]
            btn.setText(str(d.day()))

            is_other = d.month() != self._view_month
            is_selected = d == self._selected
            is_today = d == today
            is_weekend = (not is_other) and (d.dayOfWeek() >= 6)

            btn.setProperty("other", "true" if is_other else "false")
            btn.setProperty("weekend", "true" if is_weekend else "false")
            btn.setProperty("today", "true" if is_today else "false")
            btn.setProperty("selected", "true" if is_selected else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _on_day_clicked(self, idx: int) -> None:
        d = self._btn_dates[idx]
        if d.isValid():
            self.date_selected.emit(d)
        self.close()

    def _on_pick_today(self) -> None:
        self.date_selected.emit(QDate.currentDate())
        self.close()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        self.popup_closed.emit()
        super().closeEvent(event)

    def show_below(self, anchor_bottom_left: QPoint, anchor_top_left: QPoint) -> None:
        self.adjustSize()
        screen = QApplication.screenAt(anchor_bottom_left) or QApplication.primaryScreen()
        x = anchor_bottom_left.x()
        y = anchor_bottom_left.y() + 4
        if screen is not None:
            geo = screen.availableGeometry()
            if x + self.width() > geo.right():
                x = max(geo.left() + 4, geo.right() - self.width() - 4)
            if y + self.height() > geo.bottom():
                y = max(geo.top() + 4, anchor_top_left.y() - self.height() - 4)
        self.move(x, y)
        self.show()


class ModernDateEdit(QFrame):
    """
    Drop-in replacement for QDateEdit on InverScan Home Page.
    API compatible with QDateEdit: date(), setDate(), setDisplayFormat(), setCalendarPopup().
    """

    dateChanged = Signal(QDate)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ModernDateEdit")
        self._date: QDate = QDate.currentDate()
        self._fmt: str = "dd.MM.yyyy"
        self._dark_mode: Optional[bool] = None
        self._last_applied_dark: Optional[bool] = None
        self._updating_style: bool = False
        self._popup: Optional[ModernCalendarPopup] = None
        self._last_closed_ts: float = 0.0

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(36)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 10, 0)
        lay.setSpacing(8)

        self._lbl_date = QLabel(self._date.toString(self._fmt))
        self._lbl_date.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._icon = _CalendarIconLabel(self)
        self._icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        lay.addWidget(self._lbl_date, 1)
        lay.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignVCenter)

        self._apply_style(force=True)

    def _is_dark(self) -> bool:
        if self._dark_mode is not None:
            return self._dark_mode
        return _detect_dark_mode(self)

    def set_dark_mode(self, dark: bool) -> None:
        self._dark_mode = bool(dark)
        self._apply_style(force=False)

    def _apply_style(self, force: bool = False) -> None:
        if self._updating_style:
            return
        dark = self._is_dark()
        if not force and self._last_applied_dark is dark:
            return
        self._updating_style = True
        try:
            self._last_applied_dark = dark
            bg = "#0F172A" if dark else "#FFFFFF"
            border = "#334155" if dark else "#CBD5E1"
            hover_bd = "#10B981" if dark else "#059669"
            fg = "#F8FAFC" if dark else "#0F172A"
            ic_col = "#94A3B8" if dark else "#475569"

            self.setStyleSheet(
                f"""
                QFrame#ModernDateEdit {{
                    background-color: {bg};
                    border: 1px solid {border};
                    border-radius: 8px;
                }}
                QFrame#ModernDateEdit:hover {{
                    border: 1.5px solid {hover_bd};
                }}
                """
            )
            self._lbl_date.setStyleSheet(
                f"color: {fg}; font-size: 9.5pt; font-weight: 500; background: transparent; border: none;"
            )
            self._icon.set_color(ic_col)
        finally:
            self._updating_style = False

    # --- QDateEdit-compatible API ---
    def date(self) -> QDate:
        return QDate(self._date)

    def setDate(self, d: QDate) -> None:
        if d is not None and d.isValid():
            changed = d != self._date
            self._date = QDate(d)
            self._lbl_date.setText(self._date.toString(self._fmt))
            if changed:
                self.dateChanged.emit(self.date())

    def setDisplayFormat(self, fmt: str) -> None:
        self._fmt = fmt or "dd.MM.yyyy"
        self._lbl_date.setText(self._date.toString(self._fmt))

    def setCalendarPopup(self, _enable: bool) -> None:
        pass

    def _open_popup(self) -> None:
        if (time.monotonic() - self._last_closed_ts) < 0.22:
            return
        self._apply_style(force=False)
        popup = ModernCalendarPopup(self._date, dark_mode=self._is_dark(), parent=self)
        popup.date_selected.connect(self.setDate)
        popup.popup_closed.connect(self._on_popup_closed)
        self._popup = popup
        bl = self.mapToGlobal(self.rect().bottomLeft())
        tl = self.mapToGlobal(self.rect().topLeft())
        popup.show_below(bl, tl)

    def _on_popup_closed(self) -> None:
        self._last_closed_ts = time.monotonic()
        self._popup = None

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._open_popup()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_F4):
            self._open_popup()
            event.accept()
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event) -> None:
        event.ignore()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if not self._updating_style and event.type() in (
            QEvent.Type.PaletteChange,
            QEvent.Type.StyleChange,
        ):
            self._apply_style(force=False)
