"""
excel_filter.py — Excel-style Column Header Filter & Sort Dropdown for PySide6 QTableView.
100% Excel behavior:
- Click anywhere on column header (except resize edge) to open filter popup
- Live search updates visible selection; pressing Enter or OK filters ONLY matched & checked items
- "Добавить выделенный фрагмент в фильтр" when searching on an already-filtered column
- Click anywhere on a list row to toggle its checkbox
- Numeric-aware search (12500 matches "12 500")
- Active sort indicator, OK disabled when 0 items checked, Light & Dark theme support
- Drop-in compatible with inverscan_qt.py (auto-reads sort state & notifies header on close)
"""

from __future__ import annotations

import re
import time
from typing import List, Optional, Set, Tuple

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPen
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
    """Horizontal header with Excel-style rounded filter dropdown buttons on every data column."""

    filter_clicked = Signal(int, QRect)

    def __init__(self, parent: Optional[QWidget] = None, skip_cols: Optional[Set[int]] = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._skip_cols: Set[int] = set(skip_cols if skip_cols is not None else {0})
        self._active_filter_cols: Set[int] = set()
        self._sort_col: Optional[int] = None
        self._sort_asc: bool = True
        self._hover_col: int = -1
        self._dark_mode: bool = False
        self._last_popup_col: int = -1
        self._last_popup_closed_ts: float = 0.0
        self.setMouseTracking(True)
        self.setSectionsClickable(True)

    def set_dark_mode(self, dark: bool) -> None:
        self._dark_mode = bool(dark)
        self.viewport().update()

    def notify_popup_closed(self, col: int) -> None:
        """Prevents immediate re-open when user clicks the same header to close popup."""
        self._last_popup_col = col
        self._last_popup_closed_ts = time.monotonic()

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

    def _is_on_resize_grip(self, pos_x: int, logical_idx: int) -> bool:
        """Keep interactive column resizing smooth near section borders."""
        if self.sectionResizeMode(logical_idx) != QHeaderView.ResizeMode.Interactive:
            return False
        sec_x = self.sectionViewportPosition(logical_idx)
        sec_w = self.sectionSize(logical_idx)
        if abs(pos_x - (sec_x + sec_w)) <= 5:
            return True
        if logical_idx > 0 and abs(pos_x - sec_x) <= 5:
            prev_col = self.logicalIndex(self.visualIndex(logical_idx) - 1)
            if prev_col >= 0 and self.sectionResizeMode(prev_col) == QHeaderView.ResizeMode.Interactive:
                return True
        return False

    def paintSection(self, painter: QPainter, rect: QRect, logicalIndex: int) -> None:
        if not rect.isValid():
            return
        painter.save()
        super().paintSection(painter, rect, logicalIndex)
        painter.restore()

        if logicalIndex in self._skip_cols or rect.width() < 28:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        br = self._btn_rect(rect)
        is_filtered = logicalIndex in self._active_filter_cols
        is_sorted = self._sort_col == logicalIndex
        is_hovered = self._hover_col == logicalIndex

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
            border = QColor("#334155" if self._dark_mode else "#CBD5E1")
            fg = QColor("#94A3B8" if self._dark_mode else "#475569")

        path = QPainterPath()
        path.addRoundedRect(QRectF(br), 4.5, 4.5)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)

        cx = br.center().x() + 0.5
        cy = br.center().y() + 0.5

        if is_filtered:
            # Draw crisp funnel icon
            painter.setPen(
                QPen(fg, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            )
            painter.setBrush(QBrush(fg))
            funnel = QPainterPath()
            funnel.moveTo(cx - 4.5, cy - 3.5)
            funnel.lineTo(cx + 4.5, cy - 3.5)
            funnel.lineTo(cx + 1.2, cy + 0.3)
            funnel.lineTo(cx + 1.2, cy + 4.0)
            funnel.lineTo(cx - 1.2, cy + 2.8)
            funnel.lineTo(cx - 1.2, cy + 0.3)
            funnel.closeSubpath()
            painter.drawPath(funnel)
        elif is_sorted:
            # Draw sort arrow (up or down)
            painter.setPen(
                QPen(fg, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            )
            painter.drawLine(QPointF(cx, cy - 4.0), QPointF(cx, cy + 4.0))
            if self._sort_asc:
                painter.drawLine(QPointF(cx - 3.2, cy - 1.0), QPointF(cx, cy - 4.2))
                painter.drawLine(QPointF(cx + 3.2, cy - 1.0), QPointF(cx, cy - 4.2))
            else:
                painter.drawLine(QPointF(cx - 3.2, cy + 1.0), QPointF(cx, cy + 4.2))
                painter.drawLine(QPointF(cx + 3.2, cy + 1.0), QPointF(cx, cy + 4.2))
        else:
            # Draw clean dropdown chevron
            painter.setPen(
                QPen(fg, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            )
            painter.drawLine(QPointF(cx - 3.4, cy - 1.4), QPointF(cx, cy + 2.2))
            painter.drawLine(QPointF(cx, cy + 2.2), QPointF(cx + 3.4, cy - 1.4))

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
            if col >= 0 and col not in self._skip_cols and not self._is_on_resize_grip(pos.x(), col):
                # Toggle debounce if user just clicked the same column to dismiss popup
                if col == self._last_popup_col and (time.monotonic() - self._last_popup_closed_ts) < 0.22:
                    self._last_popup_col = -1
                    event.accept()
                    return
                sec_x = self.sectionViewportPosition(col)
                sec_w = self.sectionSize(col)
                sec_rect = QRect(sec_x, 0, sec_w, self.height())
                self.filter_clicked.emit(col, sec_rect)
                event.accept()
                return
        super().mousePressEvent(event)


class ExcelColumnFilterPopup(QFrame):
    """Excel-style column filter popup with search, (Выбрать все), add-to-filter, and sort."""

    filter_applied = Signal(int, object)  # col, Optional[Set[str]] (None = clear filter)
    sort_requested = Signal(int, bool)    # col, ascending
    clear_all_requested = Signal()
    popup_closed = Signal(int)

    MAX_RENDERED_ITEMS = 600

    def __init__(
        self,
        col: int,
        col_title: str,
        value_counts: List[Tuple[str, int]],
        active_allowed: Optional[Set[str]] = None,
        any_filter_active: bool = False,
        is_numeric: bool = False,
        dark_mode: bool = False,
        current_sort_asc: Optional[bool] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("ExcelFilterPopup")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        self._col = col
        self._is_numeric = is_numeric
        self._owner_parent = parent

        # Auto-detect active sort state from parent.scan_model if caller didn't pass it
        if current_sort_asc is None and parent is not None:
            scan_model = getattr(parent, "scan_model", None)
            if scan_model is not None and hasattr(scan_model, "sort_state"):
                try:
                    sc, sa = scan_model.sort_state()
                    if sc == col:
                        current_sort_asc = bool(sa)
                except Exception:
                    pass

        self._value_counts: List[Tuple[str, int]] = list(value_counts)
        self._all_values: List[str] = [v for v, _ in self._value_counts]
        self._all_values_set: Set[str] = set(self._all_values)
        self._has_existing_col_filter: bool = active_allowed is not None
        self._initial_checked: Set[str] = (
            set(active_allowed) & self._all_values_set
            if active_allowed is not None
            else set(self._all_values_set)
        )
        # Main selection state (used when search box is empty)
        self._checked_values: Set[str] = set(self._initial_checked)
        # Search-mode selection state (Excel behavior: when typing search, only matched items are checked)
        self._search_checked: Set[str] = set()
        self._in_search_mode: bool = False
        self._visible_vals: List[str] = []

        self._dark = dark_mode
        self.setFixedWidth(286)

        bg = "#151E32" if dark_mode else "#FFFFFF"
        sub = "#0F172A" if dark_mode else "#F8FAFC"
        border = "#334155" if dark_mode else "#CBD5E1"
        fg = "#F8FAFC" if dark_mode else "#0F172A"
        muted = "#94A3B8" if dark_mode else "#475569"
        hover = "#1E293B" if dark_mode else "#F1F5F9"
        active_bg = "#1E3A8A" if dark_mode else "#EFF6FF"
        active_fg = "#93C5FD" if dark_mode else "#1D4ED8"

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
            QPushButton#PopupMenuBtn[active="true"] {{
                background: {active_bg};
                color: {active_fg};
                font-weight: 700;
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
        btn_asc.setProperty("active", "true" if current_sort_asc is True else "false")
        btn_asc.setIcon(make_icon("sort_asc", active_fg if current_sort_asc is True else muted, 15))
        btn_asc.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_asc.clicked.connect(lambda: self._emit_sort(True))

        btn_desc = QPushButton("  Сортировка по убыванию" if is_numeric else "  Сортировка от Я до А")
        btn_desc.setObjectName("PopupMenuBtn")
        btn_desc.setProperty("active", "true" if current_sort_asc is False else "false")
        btn_desc.setIcon(make_icon("sort_desc", active_fg if current_sort_asc is False else muted, 15))
        btn_desc.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_desc.clicked.connect(lambda: self._emit_sort(False))

        lay.addWidget(btn_asc)
        lay.addWidget(btn_desc)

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

        # Search input (Enter = instant OK, just like Excel!)
        self.inp_search = QLineEdit()
        self.inp_search.setObjectName("PopupSearch")
        self.inp_search.setPlaceholderText("Поиск значения...")
        self.inp_search.setClearButtonEnabled(True)
        self.inp_search.textChanged.connect(self._on_search_changed)
        self.inp_search.returnPressed.connect(self._on_accept)
        lay.addWidget(self.inp_search)

        # (Выбрать все) / (Выбрать все результаты поиска)
        self.chk_all = QCheckBox("(Выбрать все)")
        self.chk_all.setTristate(False)
        self.chk_all.setStyleSheet(f"color: {fg}; font-weight: 600; font-size: 9pt; padding-left: 2px;")
        self.chk_all.clicked.connect(self._on_toggle_all)
        lay.addWidget(self.chk_all)

        # Excel-style "Add current selection to filter" (shown when searching on an already-filtered column)
        self.chk_add_to_filter = QCheckBox("Добавить выделенный фрагмент в фильтр")
        self.chk_add_to_filter.setStyleSheet(f"color: {muted}; font-size: 8.5pt; padding-left: 2px;")
        self.chk_add_to_filter.setVisible(False)
        lay.addWidget(self.chk_add_to_filter)

        # Value list (click anywhere on row toggles checkbox)
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("PopupList")
        self.list_widget.setFixedHeight(215)
        self.list_widget.itemChanged.connect(self._on_item_changed)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        lay.addWidget(self.list_widget)

        # Info hint when list has >600 unique items or 0 matches
        self.lbl_limit_hint = QLabel("")
        self.lbl_limit_hint.setStyleSheet(f"color: {muted}; font-size: 8pt; padding-left: 2px;")
        self.lbl_limit_hint.setVisible(False)
        lay.addWidget(self.lbl_limit_hint)

        # Footer OK / Cancel
        foot = QHBoxLayout()
        foot.setSpacing(8)
        btn_cancel = QPushButton("Отмена")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.clicked.connect(self.close)

        self.btn_ok = QPushButton("ОК")
        self.btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ok.setStyleSheet(
            "QPushButton { background: #059669; color: #FFFFFF; border: none; border-radius: 7px; padding: 6px 18px; font-weight: 700; }"
            "QPushButton:hover { background: #047857; }"
            "QPushButton:disabled { background: #94A3B8; color: #E2E8F0; }"
        )
        self.btn_ok.clicked.connect(self._on_accept)

        foot.addStretch(1)
        foot.addWidget(btn_cancel)
        foot.addWidget(self.btn_ok)
        lay.addLayout(foot)

        self._populate_list("")

    def _active_checked_set(self) -> Set[str]:
        return self._search_checked if self._in_search_mode else self._checked_values

    def _matches_query(self, val: str, q_low: str, q_compact: str) -> bool:
        v_low = val.lower()
        if q_low in v_low:
            return True
        if self._is_numeric and q_compact:
            if q_compact in v_low.replace(" ", "").replace("\u00a0", "").replace(",", "."):
                return True
        return False

    def _on_search_changed(self, query: str) -> None:
        q = (query or "").strip()
        if q:
            self._in_search_mode = True
            self.chk_all.setText("(Выбрать все результаты поиска)")
            self.chk_add_to_filter.setVisible(self._has_existing_col_filter)
            # Excel behavior: every new search auto-selects all matching values
            q_low = q.lower()
            q_compact = q_low.replace(" ", "").replace(",", ".")
            self._search_checked = {
                val for val, _ in self._value_counts if self._matches_query(val, q_low, q_compact)
            }
        else:
            self._in_search_mode = False
            self.chk_all.setText("(Выбрать все)")
            self.chk_add_to_filter.setVisible(False)
        self._populate_list(q)

    def _populate_list(self, query: str) -> None:
        q_low = (query or "").strip().lower()
        q_compact = q_low.replace(" ", "").replace(",", ".")
        checked_set = self._active_checked_set()

        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        visible_vals: List[str] = []
        shown = 0
        for val, cnt in self._value_counts:
            if q_low and not self._matches_query(val, q_low, q_compact):
                continue
            visible_vals.append(val)
            if shown < self.MAX_RENDERED_ITEMS:
                it = QListWidgetItem(f"{val}  ({cnt})")
                it.setData(Qt.ItemDataRole.UserRole, val)
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(
                    Qt.CheckState.Checked if val in checked_set else Qt.CheckState.Unchecked
                )
                self.list_widget.addItem(it)
                shown += 1
        self.list_widget.blockSignals(False)

        self._visible_vals = visible_vals
        if len(visible_vals) > self.MAX_RENDERED_ITEMS:
            self.lbl_limit_hint.setText(
                f"Показано {self.MAX_RENDERED_ITEMS} из {len(visible_vals)} — уточните поиск"
            )
            self.lbl_limit_hint.setVisible(True)
        elif not visible_vals:
            self.lbl_limit_hint.setText("Совпадений не найдено")
            self.lbl_limit_hint.setVisible(True)
        else:
            self.lbl_limit_hint.setVisible(False)

        self._sync_select_all_and_ok()

    def _sync_select_all_and_ok(self) -> None:
        vis = self._visible_vals
        checked_set = self._active_checked_set()
        self.chk_all.blockSignals(True)
        if not vis:
            self.chk_all.setTristate(False)
            self.chk_all.setCheckState(Qt.CheckState.Unchecked)
            self.btn_ok.setEnabled(False)
        else:
            checked_n = sum(1 for v in vis if v in checked_set)
            if checked_n == 0:
                self.chk_all.setTristate(False)
                self.chk_all.setCheckState(Qt.CheckState.Unchecked)
            elif checked_n == len(vis):
                self.chk_all.setTristate(False)
                self.chk_all.setCheckState(Qt.CheckState.Checked)
            else:
                self.chk_all.setTristate(True)
                self.chk_all.setCheckState(Qt.CheckState.PartiallyChecked)
            # In Excel, OK is enabled only when at least 1 value is selected
            if self._in_search_mode:
                self.btn_ok.setEnabled(checked_n > 0)
            else:
                self.btn_ok.setEnabled(len(checked_set) > 0)
        self.chk_all.blockSignals(False)

    def _on_toggle_all(self) -> None:
        vis = self._visible_vals
        checked_set = self._active_checked_set()
        all_checked = bool(vis) and all(v in checked_set for v in vis)
        if all_checked:
            for v in vis:
                checked_set.discard(v)
        else:
            for v in vis:
                checked_set.add(v)
        self._populate_list(self.inp_search.text())

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        """Allow clicking anywhere on the row text to toggle the checkbox (not just the tiny box)."""
        vp_pos = self.list_widget.viewport().mapFromGlobal(self.cursor().pos())
        item_rect = self.list_widget.visualItemRect(item)
        if vp_pos.x() > item_rect.left() + 26:
            new_state = (
                Qt.CheckState.Unchecked
                if item.checkState() == Qt.CheckState.Checked
                else Qt.CheckState.Checked
            )
            item.setCheckState(new_state)

    def _on_item_changed(self, item: QListWidgetItem) -> None:
        val = item.data(Qt.ItemDataRole.UserRole)
        checked_set = self._active_checked_set()
        if item.checkState() == Qt.CheckState.Checked:
            checked_set.add(val)
        else:
            checked_set.discard(val)
        self._sync_select_all_and_ok()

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
        if not self.btn_ok.isEnabled():
            return
        if self._in_search_mode:
            selected = {v for v in self._visible_vals if v in self._search_checked}
            if self.chk_add_to_filter.isVisible() and self.chk_add_to_filter.isChecked():
                selected |= self._initial_checked
        else:
            selected = set(self._checked_values)

        if not selected:
            return

        # If every available value is checked, clear filter for this column (fast O(1) mode)
        if self._all_values_set and self._all_values_set.issubset(selected):
            self.filter_applied.emit(self._col, None)
        else:
            self.filter_applied.emit(self._col, selected)
        self.close()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._on_accept()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        self.popup_closed.emit(self._col)
        # Auto-notify parent header for smooth toggle debounce even without modifying inverscan_qt.py
        if self._owner_parent is not None:
            tv = getattr(self._owner_parent, "table_view", None)
            fh = getattr(tv, "filter_header", None) if tv is not None else None
            if fh is not None and hasattr(fh, "notify_popup_closed"):
                try:
                    fh.notify_popup_closed(self._col)
                except Exception:
                    pass
        super().closeEvent(event)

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
