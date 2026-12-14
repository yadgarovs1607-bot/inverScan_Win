"""
excel_filter.py — Excel-style Column Header Filter & Sort Dropdown for PySide6 QTableView.
Soft rounded header dropdown buttons, cascading unique values, (Выбрать все),
live search inside popup, A->Я / Я->A (and numeric) sorting, Light & Dark theme support.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui_icons import make_icon


def natural_sort_key(text: str):
    """Natural sort key so A-2 comes before A-10 and numeric strings sort cleanly."""
    parts = re.split(r"(\d+(?:\.\d+)?)", text or "")
    key = []
    for p in parts:
        if not p:
            continue
        try:
            key.append((0, float(p), ""))
        except ValueError:
            key.append((1, 0.0, p.lower()))
    return key


class ExcelFilterHeaderView(QHeaderView):
    """Horizontal header that paints a soft rounded filter dropdown button on every data column."""

    filter_clicked = Signal(int, QRect)

    def __init__(self, parent: Optional[QWidget] = None, skip_cols: Optional[Set[int]] = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._skip_cols: Set[int] = set(skip_cols if skip_cols is not None else {0})
        self._active_filter_cols: Set[int] = set()
        self._sort_col: Optional[int] = None
        self._sort_asc: bool = True
        self._hover_col: int = -1
        self._dark_mode: bool = False
        self.setMouseTracking(True)
        self.setSectionsClickable(True)

    def set_dark_mode(self, dark: bool) -> None:
        self._dark_mode = bool(dark)
        self.viewport().update()

    def set_filter_state(
        self,
        active_cols: Set[int],
        sort_col: Optional[int],
        sort_asc: bool,
    ) -> None:
        self._active_filter_cols = set(active_cols)
        self._sort_col = sort_col
        self._sort_asc = sort_asc
        self.viewport().update()

    def _btn_rect(self, rect: QRect) -> QRect:
        sz = 18
        x = rect.right() - sz - 5
        y = rect.top() + (rect.height() - sz) // 2
        return QRect(x, y, sz, sz)

    def paintSection(self, painter: QPainter, rect: QRect, logicalIndex: int) -> None:
        if not rect.isValid():
            return
        painter.save()
        # Draw base section via Qt style
        super().paintSection(painter, rect, logicalIndex)
        painter.restore()

        if logicalIndex in self._skip_cols or rect.width() < 34:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        br = self._btn_rect(rect)
        is_filtered = logicalIndex in self._active_filter_cols
        is_sorted = self._sort_col == logicalIndex
        is_hovered = self._hover_col == logicalIndex

        # Soft rounded pill background for the dropdown button
        if is_filtered:
            bg = QColor("#065F46" if self._dark_mode else "#D1FAE5")
            border = QColor("#10B981" if self._dark_mode else "#6EE7B7")
            fg = QColor("#6EE7B7" if self._dark_mode else "#047857")
        elif is_sorted:
            bg = QColor("#1E3A8A" if self._dark_mode else "#DBEAFE")
            border = QColor("#3B82F6" if self._dark_mode else "#93C5FD")
            fg = QColor("#93C5FD" if self._dark_mode else "#1D4ED8")
        elif is_hovered:
            bg = QColor("#1E293B" if self._dark_mode else "#E2E8F0")
            border = QColor("#334155" if self._dark_mode else "#CBD5E1")
            fg = QColor("#F8FAFC" if self._dark_mode else "#0F172A")
        else:
            bg = QColor("#162033" if self._dark_mode else "#F1F5F9")
            border = QColor("#263449" if self._dark_mode else "#E2E8F0")
            fg = QColor("#94A3B8" if self._dark_mode else "#64748B")

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(QRectF(br), 5.0, 5.0)

        # Draw crisp icon inside soft button: funnel if filtered, arrow if sorted, soft chevron otherwise
        cx = br.center().x() + 0.5
        cy = br.center().y() + 0.5
        pen = QPen(fg, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if is_filtered:
            path = QPainterPath()
            path.moveTo(cx - 4.2, cy - 3.2)
            path.lineTo(cx + 4.2, cy - 3.2)
            path.lineTo(cx + 1.2, cy + 0.4)
            path.lineTo(cx + 1.2, cy + 3.8)
            path.lineTo(cx - 1.2, cy + 2.6)
            path.lineTo(cx - 1.2, cy + 0.4)
            path.closeSubpath()
            painter.setBrush(QBrush(fg))
            painter.drawPath(path)
        elif is_sorted:
            if self._sort_asc:
                painter.drawLine(QPointF(cx, cy + 3.5), QPointF(cx, cy - 3.5))
                painter.drawLine(QPointF(cx - 3.0, cy - 0.5), QPointF(cx, cy - 3.5))
                painter.drawLine(QPointF(cx + 3.0, cy - 0.5), QPointF(cx, cy - 3.5))
            else:
                painter.drawLine(QPointF(cx, cy - 3.5), QPointF(cx, cy + 3.5))
                painter.drawLine(QPointF(cx - 3.0, cy + 0.5), QPointF(cx, cy + 3.5))
                painter.drawLine(QPointF(cx + 3.0, cy + 0.5), QPointF(cx, cy + 3.5))
        else:
            painter.drawLine(QPointF(cx - 3.2, cy - 1.2), QPointF(cx, cy + 2.0))
            painter.drawLine(QPointF(cx, cy + 2.0), QPointF(cx + 3.2, cy - 1.2))

        painter.restore()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        col = self.logicalIndexAt(pos)
        if col != self._hover_col:
            self._hover_col = col
            self.viewport().update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        if self._hover_col != -1:
            self._hover_col = -1
            self.viewport().update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            col = self.logicalIndexAt(pos)
            if col >= 0 and col not in self._skip_cols:
                sec_x = self.sectionViewportPosition(col)
                sec_w = self.sectionSize(col)
                sec_rect = QRect(sec_x, 0, sec_w, self.height())
                # Avoid intercepting column resize handle (last 4px)
                if pos.x() <= sec_rect.right() - 4:
                    self.filter_clicked.emit(col, sec_rect)
                    return
        super().mousePressEvent(event)


class ExcelColumnFilterPopup(QFrame):
    """Floating Excel-like column filter & sort popup."""

    filter_applied = Signal(int, object)  # col, Optional[Set[str]] (None = all / cleared)
    sort_requested = Signal(int, bool)    # col, ascending
    clear_all_requested = Signal()

    def __init__(
        self,
        col: int,
        col_title: str,
        value_counts: List[Tuple[str, int]],
        active_allowed: Optional[Set[str]],
        any_filter_active: bool,
        is_numeric: bool = False,
        dark_mode: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("ExcelFilterPopup")
        self._col = col
        self._value_counts = value_counts
        self._all_values: List[str] = [v for v, _ in value_counts]
        self._checked_values: Set[str] = (
            set(active_allowed) if active_allowed is not None else set(self._all_values)
        )
        self._dark = dark_mode
        self.setFixedWidth(272)

        bg = "#151E32" if dark_mode else "#FFFFFF"
        sub = "#0F172A" if dark_mode else "#F8FAFC"
        border = "#334155" if dark_mode else "#CBD5E1"
        fg = "#F8FAFC" if dark_mode else "#0F172A"
        muted = "#94A3B8" if dark_mode else "#475569"
        hover = "#1E293B" if dark_mode else "#F1F5F9"

        self.setStyleSheet(
            f"""
            QFrame#ExcelFilterPopup {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 10px;
            }}
            QPushButton#PopupMenuBtn {{
                background: transparent;
                color: {fg};
                border: none;
                border-radius: 6px;
                padding: 6px 8px;
                text-align: left;
                font-size: 9pt;
                font-weight: 500;
            }}
            QPushButton#PopupMenuBtn:hover {{
                background: {hover};
            }}
            QPushButton#PopupMenuBtn:disabled {{
                color: {muted};
            }}
            QLineEdit#PopupSearch {{
                background: {sub};
                color: {fg};
                border: 1px solid {border};
                border-radius: 7px;
                padding: 5px 9px;
                font-size: 9pt;
            }}
            QLineEdit#PopupSearch:focus {{
                border: 1.5px solid #10B981;
            }}
            QListWidget#PopupList {{
                background: {sub};
                color: {fg};
                border: 1px solid {border};
                border-radius: 7px;
                outline: 0;
                font-size: 9pt;
            }}
            QListWidget#PopupList::item {{
                padding: 3px 4px;
            }}
            QListWidget#PopupList::item:hover {{
                background: {hover};
            }}
            """
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(6)

        lbl_hdr = QLabel(f"Фильтр: {col_title}")
        lbl_hdr.setStyleSheet(f"color: {muted}; font-size: 8pt; font-weight: 700; padding-left: 4px;")
        lay.addWidget(lbl_hdr)

        # Sort buttons
        btn_asc = QPushButton("  Сортировка по возрастанию" if is_numeric else "  Сортировка от А до Я")
        btn_asc.setObjectName("PopupMenuBtn")
        btn_asc.setIcon(make_icon("sort_asc", muted, 15))
        btn_asc.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_asc.clicked.connect(lambda: self._emit_sort(True))

        btn_desc = QPushButton("  Сортировка по убыванию" if is_numeric else "  Сортировка от Я до А")
        btn_desc.setObjectName("PopupMenuBtn")
        btn_desc.setIcon(make_icon("sort_desc", muted, 15))
        btn_desc.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_desc.clicked.connect(lambda: self._emit_sort(False))

        lay.addWidget(btn_asc)
        lay.addWidget(btn_desc)

        # Divider
        div1 = QFrame()
        div1.setFixedHeight(1)
        div1.setStyleSheet(f"background: {border};")
        lay.addWidget(div1)

        # Clear buttons
        btn_clear_col = QPushButton(f"  Сбросить фильтр «{col_title}»")
        btn_clear_col.setObjectName("PopupMenuBtn")
        btn_clear_col.setIcon(make_icon("filter", "#DC2626" if active_allowed is not None else muted, 14))
        btn_clear_col.setEnabled(active_allowed is not None)
        btn_clear_col.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear_col.clicked.connect(self._on_clear_col)
        lay.addWidget(btn_clear_col)

        if any_filter_active:
            btn_clear_all = QPushButton("  Сбросить все фильтры")
            btn_clear_all.setObjectName("PopupMenuBtn")
            btn_clear_all.setIcon(make_icon("trash", "#DC2626", 14))
            btn_clear_all.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_clear_all.clicked.connect(self._on_clear_all)
            lay.addWidget(btn_clear_all)

        # Search input
        self.inp_search = QLineEdit()
        self.inp_search.setObjectName("PopupSearch")
        self.inp_search.setPlaceholderText("Поиск значения...")
        self.inp_search.setClearButtonEnabled(True)
        self.inp_search.textChanged.connect(self._populate_list)
        lay.addWidget(self.inp_search)

        # (Выбрать все) checkbox
        self.chk_all = QCheckBox("(Выбрать все)")
        self.chk_all.setStyleSheet(f"color: {fg}; font-weight: 600; font-size: 9pt; padding-left: 2px;")
        self.chk_all.clicked.connect(self._on_toggle_all)
        lay.addWidget(self.chk_all)

        # Value list
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("PopupList")
        self.list_widget.setFixedHeight(210)
        self.list_widget.itemChanged.connect(self._on_item_changed)
        lay.addWidget(self.list_widget)

        # Footer OK / Cancel
        foot = QHBoxLayout()
        foot.setSpacing(8)
        btn_cancel = QPushButton("Отмена")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.clicked.connect(self.close)

        btn_ok = QPushButton("ОК")
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.setStyleSheet(
            "QPushButton { background: #059669; color: #FFFFFF; border: none; border-radius: 7px; padding: 6px 18px; font-weight: 700; }"
            "QPushButton:hover { background: #047857; }"
        )
        btn_ok.clicked.connect(self._on_accept)

        foot.addStretch(1)
        foot.addWidget(btn_cancel)
        foot.addWidget(btn_ok)
        lay.addLayout(foot)

        self._populate_list("")

    def _populate_list(self, query: str) -> None:
        q = (query or "").strip().lower()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        visible_vals: List[str] = []
        # Cap rendered checkbox rows at 600 for instant popup open even on 15,000 unique barcodes
        shown = 0
        for val, cnt in self._value_counts:
            if q and q not in val.lower():
                continue
            visible_vals.append(val)
            if shown < 600:
                it = QListWidgetItem(f"{val}  ({cnt})")
                it.setData(Qt.ItemDataRole.UserRole, val)
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(
                    Qt.CheckState.Checked if val in self._checked_values else Qt.CheckState.Unchecked
                )
                self.list_widget.addItem(it)
                shown += 1
        self.list_widget.blockSignals(False)
        self._visible_vals = visible_vals
        self._sync_select_all_checkbox()

    def _sync_select_all_checkbox(self) -> None:
        vis = getattr(self, "_visible_vals", [])
        if not vis:
            self.chk_all.setCheckState(Qt.CheckState.Unchecked)
            return
        checked_n = sum(1 for v in vis if v in self._checked_values)
        if checked_n == 0:
            self.chk_all.setCheckState(Qt.CheckState.Unchecked)
        elif checked_n == len(vis):
            self.chk_all.setCheckState(Qt.CheckState.Checked)
        else:
            self.chk_all.setCheckState(Qt.CheckState.PartiallyChecked)

    def _on_toggle_all(self) -> None:
        vis = getattr(self, "_visible_vals", [])
        # If currently checked, uncheck all visible; otherwise check all visible
        all_checked = bool(vis) and all(v in self._checked_values for v in vis)
        if all_checked:
            for v in vis:
                self._checked_values.discard(v)
        else:
            for v in vis:
                self._checked_values.add(v)
        self._populate_list(self.inp_search.text())

    def _on_item_changed(self, item: QListWidgetItem) -> None:
        val = item.data(Qt.ItemDataRole.UserRole)
        if item.checkState() == Qt.CheckState.Checked:
            self._checked_values.add(val)
        else:
            self._checked_values.discard(val)
        self._sync_select_all_checkbox()

    def _emit_sort(self, ascending: bool) -> None:
        self.sort_requested.emit(self._col, ascending)
        self.close()

    def _on_clear_col(self) -> None:
        self.filter_applied.emit(self._col, None)
        self.close()

    def _on_clear_all(self) -> None:
        self.clear_all_requested.emit()
        self.close()

    def _on_accept(self) -> None:
        # If every available value is checked, clear filter for this column (fast O(1) mode)
        if len(self._checked_values) >= len(self._all_values) and set(self._all_values).issubset(self._checked_values):
            self.filter_applied.emit(self._col, None)
        else:
            self.filter_applied.emit(self._col, set(self._checked_values))
        self.close()

    def show_below(self, global_pos: QPoint) -> None:
        self.adjustSize()
        screen = QApplication.screenAt(global_pos) or QApplication.primaryScreen()
        x, y = global_pos.x(), global_pos.y()
        if screen is not None:
            geo = screen.availableGeometry()
            if x + self.width() > geo.right():
                x = max(geo.left() + 4, geo.right() - self.width() - 4)
            if y + self.height() > geo.bottom():
                y = max(geo.top() + 4, geo.bottom() - self.height() - 4)
        self.move(x, y)
        self.show()
        self.inp_search.setFocus()
