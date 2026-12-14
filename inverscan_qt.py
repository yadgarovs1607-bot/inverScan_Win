import atexit
import os
import re
import sys
import random
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import (
    QAbstractTableModel,
    QDate,
    QEasingCurve,
    QEvent,
    QItemSelection,
    QItemSelectionModel,
    QModelIndex,
    QRect,
    Qt,
    QThread,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QKeyEvent,
    QKeySequence,
    QPainter,
    QPen,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import audio_engine
import core_engine

APP_VERSION = "2.6.1"

DEPARTMENTS = [
    "FMCG",
    "Игрушки + Канцтовары",
    "Одежда и обувь",
    "Все отделы",
]

LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1)]

COL_NUM = 0
COL_LOC = 1
COL_ART = 2
COL_BC = 3
COL_QTY = 4
COL_NAME = 5
COL_DEPT = 6
COL_TYPE = 7
COL_LSP = 8
COL_STATUS = 9

EXCEL_COLS = (COL_BC, COL_QTY)
SPACER_ROWS = 3


def fmt_qty(val: Any) -> str:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return "0"
    if abs(f - round(f)) < 1e-6:
        return str(int(round(f)))
    return f"{f:.3f}".rstrip("0").rstrip(".")


def fmt_money(val: Any) -> str:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return "0"
    if f == 0:
        return "0"
    return f"{f:,.0f}".replace(",", " ")


def parse_clipboard_pairs(text: str) -> List[Tuple[str, float]]:
    """Парсит 1 столбец штрихкодов или 2 столбца (Штрихкод TAB Кол-во) из Excel."""
    pairs: List[Tuple[str, float]] = []
    if not text:
        return pairs
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if "\t" in line:
            parts = [p.strip() for p in line.split("\t") if p.strip() != ""]
        elif ";" in line:
            parts = [p.strip() for p in line.split(";") if p.strip() != ""]
        else:
            parts = line.split()
        if not parts:
            continue
        bc = parts[0].strip()
        low = bc.lower()
        if low in ("штрихкод", "barcode", "shtrix", "код", "артикул"):
            continue
        qty = 1.0
        if len(parts) >= 2:
            q = core_engine.to_float(parts[1], 1.0)
            if q > 0:
                qty = q
        pairs.append((bc, qty))
    return pairs


# =============================================================================
# Background Workers (Zero UI Freeze, 0% Idle CPU)
# =============================================================================
class TaskWorker(QThread):
    finished_ok = Signal(object)
    finished_err = Signal(str)

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        try:
            res = self._fn(*self._args, **self._kwargs)
            self.finished_ok.emit(res)
        except Exception as exc:
            self.finished_err.emit(str(exc))


# =============================================================================
# Virtualized Table Model (15,000+ rows @ 60 FPS, 0% Idle CPU)
# =============================================================================
class ScanTableModel(QAbstractTableModel):
    HEADERS = [
        "№",
        "Локация",
        "Артикул",
        "Штрихкод",
        "Кол-во",
        "Наименование",
        "Отдел",
        "Вид товара",
        "LSP",
        "Статус",
    ]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._all_items: List[dict] = []
        self._rows: List[dict] = []
        self._target_dept: str = "Все отделы"
        self._filter_loc: str = ""
        self._filter_dept: str = ""
        self._filter_query: str = ""

        # Cached brushes & fonts for blazing-fast painting
        self._font_mono = QFont("Consolas", 10)
        self._font_mono_bold = QFont("Consolas", 10, QFont.Weight.Bold)
        self._font_bold = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        self._font_normal = QFont("Segoe UI", 9)

        self._bg_white = QBrush(QColor("#FFFFFF"))
        self._bg_zebra = QBrush(QColor("#F8FAFC"))
        self._bg_unknown = QBrush(QColor("#FEE2E2"))
        self._bg_mismatch = QBrush(QColor("#FEF9C3"))

        self._fg_default = QBrush(QColor("#0F172A"))
        self._fg_muted = QBrush(QColor("#64748B"))
        self._fg_unknown = QBrush(QColor("#991B1B"))
        self._fg_mismatch = QBrush(QColor("#713F12"))
        self._fg_ok = QBrush(QColor("#15803D"))
        self._fg_loc = QBrush(QColor("#1D4ED8"))

    def set_dark_mode(self, dark: bool) -> None:
        if dark:
            self._bg_white = QBrush(QColor("#0F172A"))
            self._bg_zebra = QBrush(QColor("#162033"))
            self._bg_unknown = QBrush(QColor("#3F1518"))
            self._bg_mismatch = QBrush(QColor("#3B2A0C"))
            self._fg_default = QBrush(QColor("#E2E8F0"))
            self._fg_muted = QBrush(QColor("#94A3B8"))
            self._fg_unknown = QBrush(QColor("#FCA5A5"))
            self._fg_mismatch = QBrush(QColor("#FDE68A"))
            self._fg_ok = QBrush(QColor("#4ADE80"))
            self._fg_loc = QBrush(QColor("#60A5FA"))
        else:
            self._bg_white = QBrush(QColor("#FFFFFF"))
            self._bg_zebra = QBrush(QColor("#F8FAFC"))
            self._bg_unknown = QBrush(QColor("#FEE2E2"))
            self._bg_mismatch = QBrush(QColor("#FEF9C3"))
            self._fg_default = QBrush(QColor("#0F172A"))
            self._fg_muted = QBrush(QColor("#64748B"))
            self._fg_unknown = QBrush(QColor("#991B1B"))
            self._fg_mismatch = QBrush(QColor("#713F12"))
            self._fg_ok = QBrush(QColor("#15803D"))
            self._fg_loc = QBrush(QColor("#1D4ED8"))
        self.layoutChanged.emit()

    def set_target_dept(self, dept: str) -> None:
        self._target_dept = dept or "Все отделы"

    def set_items(self, items: List[dict]) -> None:
        self._all_items = list(items)
        self._rebuild_visible()

    def all_items(self) -> List[dict]:
        return self._all_items

    def visible_items(self) -> List[dict]:
        return self._rows

    def real_row_count(self) -> int:
        return len(self._rows)

    def set_filters(self, loc: str = "", dept: str = "", query: str = "") -> None:
        self._filter_loc = loc or ""
        self._filter_dept = dept or ""
        self._filter_query = (query or "").strip().lower()
        self._rebuild_visible()

    def _matches_filter(self, it: dict) -> bool:
        if self._filter_loc and (it.get("location") or "") != self._filter_loc:
            return False
        if self._filter_dept:
            if self._filter_dept == "__UNKNOWN__":
                if it.get("is_known"):
                    return False
            elif self._filter_dept == "__OTHER__":
                if not core_engine.is_dept_mismatch(self._target_dept, it.get("department", ""), bool(it.get("is_known"))):
                    return False
            else:
                if (it.get("department") or "") != self._filter_dept:
                    return False
        if self._filter_query:
            q = self._filter_query
            hay = (
                f"{it.get('barcode', '')} {it.get('article', '')} "
                f"{it.get('product_name', '')} {it.get('location', '')} "
                f"{it.get('department', '')}"
            ).lower()
            if q not in hay:
                return False
        return True

    def _rebuild_visible(self) -> None:
        self.beginResetModel()
        if not self._filter_loc and not self._filter_dept and not self._filter_query:
            self._rows = list(self._all_items)
        else:
            self._rows = [it for it in self._all_items if self._matches_filter(it)]
        self.endResetModel()

    def append_item(self, item: dict) -> Optional[int]:
        self._all_items.append(item)
        if not self._matches_filter(item):
            return None
        row_idx = len(self._rows)
        self.beginInsertRows(QModelIndex(), row_idx, row_idx)
        self._rows.append(item)
        self.endInsertRows()
        return row_idx

    def append_items_bulk(self, items: List[dict]) -> int:
        if not items:
            return max(0, len(self._rows) - 1)
        self._all_items.extend(items)
        matched = [it for it in items if self._matches_filter(it)]
        if matched:
            start = len(self._rows)
            end = start + len(matched) - 1
            self.beginInsertRows(QModelIndex(), start, end)
            self._rows.extend(matched)
            self.endInsertRows()
        return max(0, len(self._rows) - 1)

    def update_item_qty(self, item_id: int, new_qty: float) -> Optional[int]:
        for it in self._all_items:
            if it["id"] == item_id:
                it["quantity"] = new_qty
                break
        for idx, it in enumerate(self._rows):
            if it["id"] == item_id:
                it["quantity"] = new_qty
                c_idx = self.index(idx, COL_QTY)
                self.dataChanged.emit(c_idx, c_idx, [Qt.ItemDataRole.DisplayRole])
                return idx
        return None

    def remove_item_ids(self, ids: Set[int]) -> None:
        if not ids:
            return
        self._all_items = [it for it in self._all_items if it["id"] not in ids]
        self._rebuild_visible()

    def item_at(self, row: int) -> Optional[dict]:
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None

    # --- QAbstractTableModel overrides ---
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        # 3 пустые строки снизу = ~78px комфортного запаса под последней строкой
        return len(self._rows) + SPACER_ROWS

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self.HEADERS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            if 0 <= section < len(self.HEADERS):
                return self.HEADERS[section]
        return None

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        if not index.isValid() or index.row() >= len(self._rows):
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        row = index.row()
        col = index.column()
        if row >= len(self._rows):
            if role == Qt.ItemDataRole.BackgroundRole:
                return self._bg_white
            return None

        it = self._rows[row]
        is_known = bool(it.get("is_known"))
        is_mismatch = core_engine.is_dept_mismatch(self._target_dept, it.get("department", ""), is_known)

        if role == Qt.ItemDataRole.DisplayRole:
            if col == COL_NUM:
                return str(row + 1)
            if col == COL_LOC:
                return it.get("location") or ""
            if col == COL_ART:
                return it.get("article") or ""
            if col == COL_BC:
                return str(it.get("barcode") or "")
            if col == COL_QTY:
                return fmt_qty(it.get("quantity", 1))
            if col == COL_NAME:
                return it.get("product_name") or ""
            if col == COL_DEPT:
                return it.get("department") or ""
            if col == COL_TYPE:
                return it.get("product_type") or ""
            if col == COL_LSP:
                return fmt_money(it.get("lsp", 0))
            if col == COL_STATUS:
                return "OK" if is_known else "НЕИЗВ."
            return ""

        if role == Qt.ItemDataRole.BackgroundRole:
            if not is_known:
                return self._bg_unknown
            if is_mismatch:
                return self._bg_mismatch
            return self._bg_zebra if (row % 2 == 1) else self._bg_white

        if role == Qt.ItemDataRole.ForegroundRole:
            if not is_known:
                return self._fg_unknown
            if is_mismatch:
                return self._fg_mismatch
            if col == COL_NUM:
                return self._fg_muted
            if col == COL_LOC:
                return self._fg_loc
            if col == COL_STATUS:
                return self._fg_ok
            return self._fg_default

        if role == Qt.ItemDataRole.FontRole:
            if col == COL_BC:
                return self._font_mono_bold
            if col == COL_ART:
                return self._font_mono
            if col in (COL_QTY, COL_LOC, COL_STATUS):
                return self._font_bold
            if col == COL_NAME and not is_known:
                return self._font_bold
            return self._font_normal

        if role == Qt.ItemDataRole.TextAlignmentRole:
            if col in (COL_NUM, COL_QTY, COL_LSP):
                return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col in (COL_LOC, COL_STATUS):
                return int(Qt.AlignmentFlag.AlignCenter)
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        if role == Qt.ItemDataRole.ToolTipRole:
            if col == COL_NAME:
                return it.get("product_name") or ""
            if not is_known:
                return "Товар не найден в базе Дата.xlsx"
            if is_mismatch:
                return f"Товар из другого отдела: {it.get('department', '')}"
        return None


# =============================================================================
# Excel-Style Cell Delegate (Crisp Excel Green Active Border & Clean Selection)
# =============================================================================
class ExcelCellDelegate(QStyledItemDelegate):
    def __init__(self, table_view: "ExcelScanTableView") -> None:
        super().__init__(table_view)
        self._view = table_view
        self._sel_fill = QColor(16, 124, 65, 38)  # Мягкий Excel-зелёный фон выделения
        self._active_pen = QPen(QColor("#107C41"), 2)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        opt = QStyleOptionViewItem(option)
        # Убираем стандартную синюю заливку Qt и пунктирный фокус — рисуем аккуратно как в Excel
        is_sel = bool(opt.state & QStyle.StateFlag.State_Selected)
        opt.state &= ~QStyle.StateFlag.State_Selected
        opt.state &= ~QStyle.StateFlag.State_HasFocus

        super().paint(painter, opt, index)

        if index.row() >= self._view.scan_model.real_row_count():
            return

        if is_sel and index.column() in EXCEL_COLS:
            painter.save()
            painter.fillRect(opt.rect, self._sel_fill)
            painter.restore()

        cur = self._view.currentIndex()
        if cur.isValid() and cur.row() == index.row() and cur.column() == index.column() and index.column() in EXCEL_COLS:
            painter.save()
            painter.setPen(self._active_pen)
            r = QRect(opt.rect.left() + 1, opt.rect.top() + 1, opt.rect.width() - 2, opt.rect.height() - 2)
            painter.drawRect(r)
            painter.restore()


# =============================================================================
# Native Excel-Grade QTableView (Arrows, Shift, Ctrl+Shift, Ctrl+C/V, Instant Qty)
# =============================================================================
class ExcelScanTableView(QTableView):
    qty_committed = Signal(int, float, int)  # item_id, new_qty, move_dir (0=return to barcode, -1=up, 1=down)
    paste_requested = Signal(str)
    delete_requested = Signal(list)  # list of item_ids
    selection_state_changed = Signal(int, bool)  # selected_cells_count, is_locked
    status_hint = Signal(str)
    return_to_barcode = Signal()
    forward_char_to_barcode = Signal(str)
    undo_requested = Signal()
    qty_scanner_aborted = Signal(int)

    def __init__(self, model: ScanTableModel, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.scan_model = model
        self.setModel(model)
        self.setItemDelegate(ExcelCellDelegate(self))

        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setWordWrap(False)
        self.setAlternatingRowColors(False)
        self.setShowGrid(True)
        self.setCornerButtonEnabled(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(26)
        self.verticalHeader().setMinimumSectionSize(26)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

        hh = self.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setStretchLastSection(False)
        widths = {
            COL_NUM: (50, QHeaderView.ResizeMode.Fixed),
            COL_LOC: (82, QHeaderView.ResizeMode.Fixed),
            COL_ART: (116, QHeaderView.ResizeMode.Interactive),
            COL_BC: (152, QHeaderView.ResizeMode.Interactive),
            COL_QTY: (80, QHeaderView.ResizeMode.Fixed),
            COL_NAME: (260, QHeaderView.ResizeMode.Stretch),
            COL_DEPT: (118, QHeaderView.ResizeMode.Interactive),
            COL_TYPE: (116, QHeaderView.ResizeMode.Interactive),
            COL_LSP: (86, QHeaderView.ResizeMode.Fixed),
            COL_STATUS: (74, QHeaderView.ResizeMode.Fixed),
        }
        for col, (w, mode) in widths.items():
            hh.setSectionResizeMode(col, mode)
            if mode != QHeaderView.ResizeMode.Stretch:
                self.setColumnWidth(col, w)

        # Anchor for Shift / Ctrl+Shift rectangular Excel selection
        self._anchor_row: int = -1
        self._anchor_col: int = COL_BC

        # Inline Excel-style instant-replace editor for Кол-во
        self._inline_editor: Optional[QLineEdit] = None
        self._editing_row: int = -1
        self._editing_item_id: int = -1

        self.selectionModel().selectionChanged.connect(self._on_selection_changed)
        self.doubleClicked.connect(self._on_double_click)

    def is_scanner_locked(self) -> bool:
        return len(self.selected_excel_cells()) > 1

    def selected_excel_cells(self) -> List[Tuple[int, int]]:
        real_n = self.scan_model.real_row_count()
        cells: List[Tuple[int, int]] = []
        for idx in self.selectionModel().selectedIndexes():
            if idx.isValid() and 0 <= idx.row() < real_n and idx.column() in EXCEL_COLS:
                cells.append((idx.row(), idx.column()))
        cells.sort()
        return cells

    def selected_row_ids(self) -> List[int]:
        rows = sorted({r for r, _ in self.selected_excel_cells()})
        if not rows:
            cur = self.currentIndex()
            if cur.isValid() and 0 <= cur.row() < self.scan_model.real_row_count():
                rows = [cur.row()]
        ids: List[int] = []
        for r in rows:
            it = self.scan_model.item_at(r)
            if it:
                ids.append(it["id"])
        return ids

    def clear_excel_selection(self) -> None:
        self._close_inline_editor(commit=False)
        self.selectionModel().clearSelection()
        self.setCurrentIndex(QModelIndex())
        self._anchor_row = -1
        self._on_selection_changed()

    def focus_cell(self, row: int, col: int, select: bool = True) -> None:
        real_n = self.scan_model.real_row_count()
        if real_n <= 0:
            return
        row = max(0, min(row, real_n - 1))
        col = col if col in EXCEL_COLS else COL_BC
        idx = self.scan_model.index(row, col)
        self._anchor_row = row
        self._anchor_col = col
        if select:
            self.selectionModel().setCurrentIndex(
                idx,
                QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Current,
            )
        else:
            self.setCurrentIndex(idx)
        if row == real_n - 1:
            bot_spacer = self.scan_model.index(self.scan_model.rowCount() - 1, col)
            self.scrollTo(bot_spacer, QAbstractItemView.ScrollHint.PositionAtBottom)
        else:
            self.scrollTo(idx, QAbstractItemView.ScrollHint.EnsureVisible)
        self.viewport().update()

    def _select_rect(self, r1: int, c1: int, r2: int, c2: int, cur_row: int, cur_col: int) -> None:
        real_n = self.scan_model.real_row_count()
        if real_n <= 0:
            return
        top = max(0, min(r1, r2))
        bot = min(real_n - 1, max(r1, r2))
        left = min(c1, c2)
        right = max(c1, c2)

        sm = self.selectionModel()
        sm.clearSelection()
        for col in EXCEL_COLS:
            if left <= col <= right:
                tl = self.scan_model.index(top, col)
                br = self.scan_model.index(bot, col)
                sm.select(
                    QItemSelection(tl, br),
                    QItemSelectionModel.SelectionFlag.Select,
                )
        cur_idx = self.scan_model.index(cur_row, cur_col)
        sm.setCurrentIndex(cur_idx, QItemSelectionModel.SelectionFlag.Current)
        if cur_row == real_n - 1:
            bot_spacer = self.scan_model.index(self.scan_model.rowCount() - 1, cur_col)
            self.scrollTo(bot_spacer, QAbstractItemView.ScrollHint.PositionAtBottom)
        else:
            self.scrollTo(cur_idx, QAbstractItemView.ScrollHint.EnsureVisible)
        self.viewport().update()

    def _on_selection_changed(self, *_args: Any) -> None:
        cells = self.selected_excel_cells()
        self.selection_state_changed.emit(len(cells), len(cells) > 1)
        self.viewport().update()

    def mousePressEvent(self, event) -> None:
        self._close_inline_editor(commit=True)
        idx = self.indexAt(event.position().toPoint())
        if not idx.isValid() or idx.row() >= self.scan_model.real_row_count():
            self.clear_excel_selection()
            self.return_to_barcode.emit()
            return
        target_col = idx.column() if idx.column() in EXCEL_COLS else COL_BC
        target_row = idx.row()
        mods = event.modifiers()
        if mods & Qt.KeyboardModifier.ShiftModifier and self._anchor_row >= 0:
            self._select_rect(self._anchor_row, self._anchor_col, target_row, target_col, target_row, target_col)
        else:
            self.focus_cell(target_row, target_col, select=True)

    def mouseMoveEvent(self, event) -> None:
        if not (event.buttons() & Qt.MouseButton.LeftButton) or self._anchor_row < 0:
            return
        idx = self.indexAt(event.position().toPoint())
        if not idx.isValid() or idx.row() >= self.scan_model.real_row_count():
            return
        target_col = idx.column() if idx.column() in EXCEL_COLS else (COL_BC if idx.column() < COL_BC else COL_QTY)
        self._select_rect(self._anchor_row, self._anchor_col, idx.row(), target_col, idx.row(), target_col)

    def _on_double_click(self, index: QModelIndex) -> None:
        if index.isValid() and index.row() < self.scan_model.real_row_count():
            if index.column() == COL_QTY:
                self._start_inline_qty_edit(index.row(), initial_text=None)
            elif index.column() == COL_BC:
                self.copy_selection_to_clipboard()

    # --- Instant-Replace Inline Editor for Кол-во ---
    def _start_inline_qty_edit(self, row: int, initial_text: Optional[str]) -> None:
        it = self.scan_model.item_at(row)
        if not it:
            return
        self._close_inline_editor(commit=False)
        idx = self.scan_model.index(row, COL_QTY)
        self.scrollTo(idx, QAbstractItemView.ScrollHint.EnsureVisible)
        rect = self.visualRect(idx)

        ed = QLineEdit(self.viewport())
        ed.setGeometry(rect.adjusted(1, 1, -1, -1))
        ed.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        ed.setStyleSheet(
            "QLineEdit { background: #FFFFFF; color: #0F172A; border: 2px solid #107C41; "
            "font-family: 'Segoe UI'; font-size: 10pt; font-weight: 600; padding: 0 4px; }"
        )
        if initial_text is not None:
            ed.setText(initial_text)
            ed.setCursorPosition(len(initial_text))
        else:
            ed.setText(fmt_qty(it.get("quantity", 1)))
            ed.selectAll()

        self._inline_editor = ed
        self._editing_row = row
        self._editing_item_id = it["id"]
        ed.installEventFilter(self)
        ed.show()
        ed.setFocus()

    def _close_inline_editor(self, commit: bool, move_dir: int = 0) -> None:
        if self._inline_editor is None:
            return
        ed = self._inline_editor
        item_id = self._editing_item_id
        text = ed.text().strip()
        self._inline_editor = None
        self._editing_row = -1
        self._editing_item_id = -1
        ed.removeEventFilter(self)
        ed.hide()
        ed.deleteLater()

        if commit and item_id >= 0:
            val = core_engine.to_float(text, -1.0)
            is_scanner_like = (
                val > 9999
                or (val <= 0 and (len(text) >= 5 or bool(re.search(r"[A-Za-zА-Яа-яЁё]", text))))
            )
            if is_scanner_like:
                self.qty_scanner_aborted.emit(item_id)
            elif val > 0:
                self.qty_committed.emit(item_id, val, move_dir)
            else:
                self.status_hint.emit("Количество должно быть больше 0.")

    def eventFilter(self, obj, event) -> bool:
        if obj is self._inline_editor and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._close_inline_editor(commit=True, move_dir=0)
                return True
            if key == Qt.Key.Key_Up:
                self._close_inline_editor(commit=True, move_dir=-1)
                return True
            if key == Qt.Key.Key_Down:
                self._close_inline_editor(commit=True, move_dir=1)
                return True
            if key == Qt.Key.Key_Escape:
                self._close_inline_editor(commit=False)
                self.setFocus()
                return True
        if obj is self._inline_editor and event.type() == QEvent.Type.FocusOut:
            self._close_inline_editor(commit=True, move_dir=-99)
        return super().eventFilter(obj, event)

    # --- Clipboard Copy (1 cell OR multi-cell TSV for Excel) ---
    def copy_selection_to_clipboard(self) -> None:
        cells = self.selected_excel_cells()
        if not cells:
            cur = self.currentIndex()
            if cur.isValid() and cur.row() < self.scan_model.real_row_count() and cur.column() in EXCEL_COLS:
                cells = [(cur.row(), cur.column())]
        if not cells:
            return

        by_row: Dict[int, Dict[int, str]] = {}
        cols_used: Set[int] = set()
        for r, c in cells:
            it = self.scan_model.item_at(r)
            if not it:
                continue
            val = str(it.get("barcode") or "") if c == COL_BC else fmt_qty(it.get("quantity", 1))
            by_row.setdefault(r, {})[c] = val
            cols_used.add(c)

        ordered_cols = sorted(cols_used)
        lines: List[str] = []
        for r in sorted(by_row.keys()):
            row_vals = [by_row[r].get(c, "") for c in ordered_cols]
            lines.append("\t".join(row_vals))

        payload = "\r\n".join(lines)
        QApplication.clipboard().setText(payload)
        self.status_hint.emit(f"Скопировано ячеек: {len(cells)} (Ctrl+V в Excel)")

    # --- Full Excel Keyboard Navigation ---
    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        real_n = self.scan_model.real_row_count()

        # Escape: снять выделение и вернуть фокус в Штрихкод
        if key == Qt.Key.Key_Escape:
            self.clear_excel_selection()
            self.return_to_barcode.emit()
            return

        # Ctrl+Z: отменить последнее действие в сеансе
        if ctrl and key == Qt.Key.Key_Z:
            self.undo_requested.emit()
            return

        # Ctrl+C: копировать 1 или N ячеек
        if ctrl and key == Qt.Key.Key_C:
            self.copy_selection_to_clipboard()
            return

        # Ctrl+V: массовая вставка из Excel
        if ctrl and key == Qt.Key.Key_V:
            clip = QApplication.clipboard().text()
            if clip:
                self.paste_requested.emit(clip)
            return

        # Ctrl+A: выделить все ячейки Штрихкод | Кол-во
        if ctrl and key == Qt.Key.Key_A:
            if real_n > 0:
                self._anchor_row = 0
                self._anchor_col = COL_BC
                self._select_rect(0, COL_BC, real_n - 1, COL_QTY, real_n - 1, COL_QTY)
            return

        if real_n <= 0:
            super().keyPressEvent(event)
            return

        # Delete: удалить выделенные строки
        if key == Qt.Key.Key_Delete:
            ids = self.selected_row_ids()
            if ids:
                self.delete_requested.emit(ids)
            return

        cur = self.currentIndex()
        cur_row = cur.row() if (cur.isValid() and cur.row() < real_n) else (real_n - 1)
        cur_col = cur.column() if (cur.isValid() and cur.column() in EXCEL_COLS) else COL_BC
        if self._anchor_row < 0 or self._anchor_row >= real_n:
            self._anchor_row = cur_row
            self._anchor_col = cur_col

        # Arrows (+ Shift, + Ctrl+Shift)
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Right):
            new_row, new_col = cur_row, cur_col
            if key == Qt.Key.Key_Up:
                new_row = 0 if ctrl else max(0, cur_row - 1)
            elif key == Qt.Key.Key_Down:
                new_row = (real_n - 1) if ctrl else min(real_n - 1, cur_row + 1)
            elif key == Qt.Key.Key_Left:
                new_col = COL_BC
            elif key == Qt.Key.Key_Right:
                new_col = COL_QTY

            if shift:
                self._select_rect(self._anchor_row, self._anchor_col, new_row, new_col, new_row, new_col)
            else:
                self.focus_cell(new_row, new_col, select=True)
            return

        # Enter на ячейке Кол-во открывает редактирование; на Штрихкод возвращает фокус сканеру
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if cur_col == COL_QTY:
                self._start_inline_qty_edit(cur_row, initial_text=None)
            else:
                self.return_to_barcode.emit()
            return

        # Мгновенная замена цифры на ячейке Кол-во (без Backspace!)
        txt = event.text()
        if not ctrl and txt and txt.isprintable():
            if self.is_scanner_locked():
                self.status_hint.emit("Сканер заблокирован (выделено несколько ячеек). Нажмите Esc или кликните в Штрихкод.")
                return
            if cur_col == COL_QTY and txt in "0123456789.,":
                self._start_inline_qty_edit(cur_row, initial_text=txt.replace(",", "."))
                return
            if cur_col == COL_BC:
                self.forward_char_to_barcode.emit(txt)
                return

        if key == Qt.Key.Key_Backspace and cur_col == COL_QTY:
            self._start_inline_qty_edit(cur_row, initial_text="")
            return

        super().keyPressEvent(event)


# =============================================================================
# Smart Barcode Input (Arrow jump to Excel grid, Ctrl+V bulk paste, *24 qty)
# =============================================================================
class BarcodeLineEdit(QLineEdit):
    jump_to_last_qty = Signal()
    jump_to_table = Signal()
    paste_bulk = Signal(str)
    escape_pressed = Signal()
    clicked_unlock = Signal()
    undo_requested = Signal()

    def mousePressEvent(self, event) -> None:
        self.clicked_unlock.emit()
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)

        if key == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            return

        if ctrl and key == Qt.Key.Key_Z and not self.text():
            self.undo_requested.emit()
            return

        if ctrl and key == Qt.Key.Key_V:
            clip = QApplication.clipboard().text() or ""
            if "\n" in clip or "\t" in clip:
                self.paste_bulk.emit(clip)
                return

        if not self.text().strip():
            if key == Qt.Key.Key_Right:
                self.jump_to_last_qty.emit()
                return
            if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                self.jump_to_table.emit()
                return

        super().keyPressEvent(event)



# =============================================================================
# Live Last-Scan Banner (280ms smooth flash + Consecutive Streak Counter)
# =============================================================================
def compute_live_streak(items: List[dict]) -> Tuple[Optional[dict], float]:
    """
    Вычисляет последний отсканированный товар и счётчик подряд идущих сканов
    одного и того же штрихкода (не меняя строки таблицы).
    Если между ними попал другой штрихкод — счётчик сбрасывается и начинается с 1.
    """
    if not items:
        return None, 0.0
    last = items[-1]
    target_bc = str(last.get("barcode") or "")
    streak = 0.0
    for it in reversed(items):
        if str(it.get("barcode") or "") == target_bc:
            streak += float(it.get("quantity") or 1.0)
        else:
            break
    return last, streak


class LiveScanBanner(QFrame):
    """
    Живая лента последнего скана:
      - Плавная 280ms вспышка (зелёная -> белая для OK, красная для неизвестных,
        жёлтая для другого отдела)
      - Крупный жирный счётчик подряд идущих одинаковых сканов (1, 2, 3, 4...)
      - Кнопка быстрой отмены Ctrl+Z
    """

    undo_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("LiveScanBanner")
        self.setFixedHeight(56)

        self._dark_mode = False
        self._accent_hex = "#CBD5E1"
        self._border_hex = "#E2E8F0"
        self._current_bg = QColor("#FFFFFF")

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 6, 14, 6)
        lay.setSpacing(12)

        # Left: Product name + barcode/dept subtitle
        txt_col = QVBoxLayout()
        txt_col.setContentsMargins(0, 0, 0, 0)
        txt_col.setSpacing(1)

        self.lbl_title = QLabel("Ожидание сканирования...")
        self.lbl_title.setStyleSheet(
            "color: #64748B; font-size: 12.5pt; font-weight: 700; background: transparent;"
        )
        self.lbl_sub = QLabel("Последний скан и счётчик повторов появятся здесь")
        self.lbl_sub.setStyleSheet(
            "color: #94A3B8; font-size: 8.5pt; font-weight: 500; background: transparent;"
        )
        txt_col.addWidget(self.lbl_title)
        txt_col.addWidget(self.lbl_sub)

        # Right: subtle Ctrl+Z button + crisp bold streak counter
        self.btn_undo = QPushButton("↶ Ctrl+Z")
        self.btn_undo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_undo.setToolTip("Отменить последнее действие (Ctrl+Z)")
        self.btn_undo.setFixedHeight(32)
        self.btn_undo.setEnabled(False)
        self.btn_undo.setStyleSheet(
            """
            QPushButton {
                background: #F8FAFC;
                color: #334155;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 0 10px;
                font-size: 8.5pt;
                font-weight: 600;
            }
            QPushButton:hover:enabled {
                background: #EFF6FF;
                border-color: #2563EB;
                color: #1D4ED8;
            }
            QPushButton:disabled {
                color: #CBD5E1;
                border-color: #E2E8F0;
                background: transparent;
            }
            """
        )
        self.btn_undo.clicked.connect(self.undo_clicked.emit)

        self.lbl_streak = QLabel("")
        self.lbl_streak.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_streak.setMinimumWidth(64)
        self.lbl_streak.setFixedHeight(40)
        self.lbl_streak.setVisible(False)

        lay.addLayout(txt_col, 1)
        lay.addWidget(self.btn_undo)
        lay.addWidget(self.lbl_streak)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(280)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)

        self._apply_frame_style("#FFFFFF")

    def _apply_frame_style(self, bg_hex: str) -> None:
        self.setStyleSheet(
            f"""
            QFrame#LiveScanBanner {{
                background: {bg_hex};
                border-top: 1px solid {self._border_hex};
                border-bottom: 1px solid {self._border_hex};
                border-left: 5px solid {self._accent_hex};
                border-right: none;
            }}
            """
        )

    def _on_anim_value(self, val: Any) -> None:
        if isinstance(val, QColor):
            self._current_bg = val
            self._apply_frame_style(val.name())

    def set_undo_enabled(self, enabled: bool, count: int = 0) -> None:
        self.btn_undo.setEnabled(enabled)
        if enabled and count > 0:
            self.btn_undo.setText(f"↶ Ctrl+Z ({count})")
        else:
            self.btn_undo.setText("↶ Ctrl+Z")

    def set_dark_mode(self, dark: bool) -> None:
        self._dark_mode = bool(dark)
        if dark:
            self.btn_undo.setStyleSheet(
                '''
                QPushButton {
                    background: #1E293B; color: #E2E8F0; border: 1px solid #334155;
                    border-radius: 6px; padding: 0 10px; font-size: 8.5pt; font-weight: 600;
                }
                QPushButton:hover:enabled {
                    background: #1E3A5F; border-color: #3B82F6; color: #93C5FD;
                }
                QPushButton:disabled {
                    color: #475569; border-color: #1E293B; background: transparent;
                }
                '''
            )
        else:
            self.btn_undo.setStyleSheet(
                '''
                QPushButton {
                    background: #F8FAFC; color: #334155; border: 1px solid #CBD5E1;
                    border-radius: 6px; padding: 0 10px; font-size: 8.5pt; font-weight: 600;
                }
                QPushButton:hover:enabled {
                    background: #EFF6FF; border-color: #2563EB; color: #1D4ED8;
                }
                QPushButton:disabled {
                    color: #CBD5E1; border-color: #E2E8F0; background: transparent;
                }
                '''
            )

    def set_idle(self) -> None:
        self._anim.stop()
        self._accent_hex = "#CBD5E1"
        self._border_hex = "#E2E8F0"
        self.lbl_title.setText("Ожидание сканирования...")
        self.lbl_title.setStyleSheet(
            "color: #64748B; font-size: 12.5pt; font-weight: 700; background: transparent;"
        )
        self.lbl_sub.setText("Последний скан и счётчик повторов появятся здесь")
        self.lbl_sub.setStyleSheet(
            "color: #94A3B8; font-size: 8.5pt; font-weight: 500; background: transparent;"
        )
        self.lbl_streak.setVisible(False)
        self._border_hex = "#334155" if self._dark_mode else "#E2E8F0"
        self._accent_hex = "#475569" if self._dark_mode else "#CBD5E1"
        self._apply_frame_style("#1E293B" if self._dark_mode else "#FFFFFF")

    def show_scan(
        self,
        item: dict,
        streak: float,
        status: str = "ok",
        animate: bool = True,
    ) -> None:
        """
        status: 'ok' | 'unknown' | 'wrong_dept'
        """
        self._anim.stop()

        bc = str(item.get("barcode") or "")
        pname = str(item.get("product_name") or "НЕИЗВЕСТНЫЙ ТОВАР")
        dept = str(item.get("department") or "")
        loc = str(item.get("location") or "")

        dm = self._dark_mode
        if status == "unknown":
            self._accent_hex = "#EF4444" if dm else "#DC2626"
            self._border_hex = "#7F1D1D" if dm else "#FCA5A5"
            flash_col = QColor("#991B1B") if dm else QColor("#FCA5A5")
            rest_col = QColor("#3B1216") if dm else QColor("#FEF2F2")
            title_col = "#FCA5A5" if dm else "#991B1B"
            sub_col = "#F87171" if dm else "#B91C1C"
            badge_bg = "#450A0A" if dm else "#FEE2E2"
            badge_fg = "#FCA5A5" if dm else "#B91C1C"
            badge_bd = "#EF4444" if dm else "#F87171"
            title_text = f"НЕИЗВЕСТНЫЙ ТОВАР  •  {bc}"
            sub_text = f"Локация: {loc}  •  Нет в базе Дата.xlsx"
        elif status == "wrong_dept":
            self._accent_hex = "#F59E0B" if dm else "#D97706"
            self._border_hex = "#78350F" if dm else "#FCD34D"
            flash_col = QColor("#854D0E") if dm else QColor("#FDE047")
            rest_col = QColor("#36260B") if dm else QColor("#FEFCE8")
            title_col = "#FDE68A" if dm else "#92400E"
            sub_col = "#FBBF24" if dm else "#B45309"
            badge_bg = "#451A03" if dm else "#FEF3C7"
            badge_fg = "#FDE68A" if dm else "#92400E"
            badge_bd = "#F59E0B"
            title_text = f"ДРУГОЙ ОТДЕЛ ({dept})  •  {pname}"
            sub_text = f"Штрихкод: {bc}  •  Локация: {loc}"
        else:
            self._accent_hex = "#22C55E" if dm else "#16A34A"
            self._border_hex = "#334155" if dm else "#E2E8F0"
            flash_col = QColor("#166534") if dm else QColor("#86EFAC")
            rest_col = QColor("#1E293B") if dm else QColor("#FFFFFF")
            title_col = "#F1F5F9" if dm else "#0F172A"
            sub_col = "#94A3B8" if dm else "#475569"
            badge_bg = "#064E3B" if dm else "#ECFDF5"
            badge_fg = "#4ADE80" if dm else "#15803D"
            badge_bd = "#22C55E" if dm else "#86EFAC"
            title_text = pname
            sub_parts = [f"Штрихкод: {bc}"]
            if dept:
                sub_parts.append(dept)
            if loc:
                sub_parts.append(loc)
            sub_text = "  •  ".join(sub_parts)

        self.lbl_title.setText(title_text)
        self.lbl_title.setStyleSheet(
            f"color: {title_col}; font-size: 12.5pt; font-weight: 700; background: transparent;"
        )
        self.lbl_sub.setText(sub_text)
        self.lbl_sub.setStyleSheet(
            f"color: {sub_col}; font-size: 8.5pt; font-weight: 600; background: transparent;"
        )

        # Bold, clearly legible streak counter (e.g. 1, 2, 3, 4...)
        s_txt = fmt_qty(streak)
        self.lbl_streak.setText(s_txt)
        self.lbl_streak.setVisible(True)
        self.lbl_streak.setStyleSheet(
            f"""
            QLabel {{
                background: {badge_bg};
                color: {badge_fg};
                border: 2px solid {badge_bd};
                border-radius: 8px;
                padding: 0 14px;
                font-size: 20pt;
                font-weight: 800;
            }}
            """
        )

        if animate:
            self._anim.setStartValue(flash_col)
            self._anim.setEndValue(rest_col)
            self._anim.start()
        else:
            self._apply_frame_style(rest_col.name())


# =============================================================================
# Main Native Desktop Window (Office / Excel Style)
# =============================================================================
APP_QSS = """
QMainWindow, QWidget#CentralRoot {
    background-color: #F3F4F6;
    color: #0F172A;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9.5pt;
}

/* Top Office Header */
QFrame#TopHeader {
    background-color: #FFFFFF;
    border-bottom: 1px solid #CBD5E1;
}
QLabel#LogoBadge {
    background-color: #107C41;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 11pt;
    border-radius: 6px;
    padding: 4px 8px;
}
QLabel#BrandTitle {
    color: #0F172A;
    font-size: 12pt;
    font-weight: 700;
}
QLabel#StatusPill {
    background-color: #F1F5F9;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#SessionPill {
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #BFDBFE;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}

/* Alert Banner */
QFrame#AlertBanner {
    border-radius: 6px;
    padding: 4px 10px;
}
QFrame#AlertBanner[level="info"] {
    background-color: #EFF6FF; border: 1px solid #93C5FD;
}
QFrame#AlertBanner[level="success"] {
    background-color: #DCFCE7; border: 1px solid #86EFAC;
}
QFrame#AlertBanner[level="warning"] {
    background-color: #FEF9C3; border: 1px solid #FDE047;
}
QFrame#AlertBanner[level="danger"] {
    background-color: #FEE2E2; border: 1px solid #FCA5A5;
}

/* Cards */
QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
}
QFrame#ResumeCard {
    background-color: #EFF6FF;
    border: 1px solid #93C5FD;
    border-radius: 8px;
}
QLabel#CardTitle {
    color: #0F172A;
    font-size: 10.5pt;
    font-weight: 700;
}
QLabel#FieldLabel {
    color: #475569;
    font-size: 8.5pt;
    font-weight: 600;
}

/* Buttons */
QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 5px 11px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}
QPushButton:pressed {
    background-color: #E2E8F0;
}
QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}
QPushButton#PrimaryBlue {
    background-color: #1D4ED8;
    color: #FFFFFF;
    border: 1px solid #1E40AF;
}
QPushButton#PrimaryBlue:hover {
    background-color: #1E40AF;
}
QPushButton#ExcelGreen {
    background-color: #107C41;
    color: #FFFFFF;
    border: 1px solid #0B6132;
}
QPushButton#ExcelGreen:hover {
    background-color: #0B6132;
}
QPushButton#DangerBtn {
    background-color: #FEE2E2;
    color: #991B1B;
    border: 1px solid #FCA5A5;
}
QPushButton#DangerBtn:hover {
    background-color: #FECACA;
}
QPushButton#KpiChip:hover, QPushButton#KpiChipWarn:hover { border-color: #2563EB; }
QPushButton#KpiChipWarn:checked, QPushButton#KpiChip:checked { background: #DC2626; color: #FFFFFF; border: 2px solid #991B1B; }
QPushButton#InfoBtn, QPushButton#ThemeBtn {
    background-color: #F1F5F9;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-radius: 13px;
    font-family: "Georgia", "Segoe UI", serif;
    font-style: italic;
    font-weight: 700;
    font-size: 10pt;
    padding: 0px;
}
QPushButton#InfoBtn:hover, QPushButton#ThemeBtn:hover {
    background-color: #EFF6FF;
    color: #1D4ED8;
    border-color: #93C5FD;
}
QPushButton#ToggleBtn {
    background-color: #FFFFFF;
    color: #334155;
    border: 1px solid #CBD5E1;
    padding: 6px 10px;
}
QPushButton#ToggleBtn:checked {
    background-color: #DBEAFE;
    color: #1D4ED8;
    border: 1px solid #2563EB;
}
QPushButton#LetterBtn {
    min-width: 30px;
    max-width: 38px;
    min-height: 28px;
    padding: 2px;
    font-weight: 700;
}
QPushButton#LetterBtn:checked {
    background-color: #1D4ED8;
    color: #FFFFFF;
    border: 1px solid #1E40AF;
}
QPushButton#LetterBtn[taken="true"] {
    background-color: #E2E8F0;
    color: #94A3B8;
    border: 1px solid #CBD5E1;
    text-decoration: line-through;
}

/* Inputs */
QLineEdit, QComboBox, QSpinBox, QDateEdit {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 5px 8px;
    min-height: 22px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus {
    border: 1.5px solid #2563EB;
}
QLineEdit#BarcodeInput {
    font-family: "Consolas", "Segoe UI", monospace;
    font-size: 11pt;
    font-weight: 700;
    border: 1.5px solid #107C41;
    padding: 5px 10px;
}
QLineEdit#BarcodeInput:focus {
    border: 2px solid #107C41;
    background-color: #F0FDF4;
}
QLineEdit#BarcodeInput[locked="true"] {
    border: 1.5px solid #94A3B8;
    background-color: #E2E8F0;
    color: #64748B;
}

/* Toolbar & KPI */
QFrame#RibbonBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #CBD5E1;
}
QFrame#SubBar {
    background-color: #F8FAFC;
    border-bottom: 1px solid #CBD5E1;
}
QLabel#LocBadge {
    background-color: #1D4ED8;
    color: #FFFFFF;
    font-size: 10.5pt;
    font-weight: 700;
    border-radius: 5px;
    padding: 4px 12px;
}
QLabel#KpiChip, QPushButton#KpiChip {
    background-color: #F8FAFC;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 3px 8px;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#KpiChipWarn, QPushButton#KpiChipWarn {
    background-color: #FEE2E2;
    color: #991B1B;
    border: 1px solid #FCA5A5;
    border-radius: 5px;
    padding: 3px 8px;
    font-size: 8.5pt;
    font-weight: 700;
}

/* Tables */
QTableView, QTableWidget {
    background-color: #FFFFFF;
    gridline-color: #E2E8F0;
    border: none;
    selection-background-color: #DBEAFE;
    selection-color: #0F172A;
}
QHeaderView::section {
    background-color: #F1F5F9;
    color: #334155;
    font-weight: 700;
    font-size: 8.5pt;
    padding: 5px 6px;
    border: none;
    border-right: 1px solid #CBD5E1;
    border-bottom: 1px solid #CBD5E1;
}
"""



DARK_QSS = """
QMainWindow, QWidget {
    background: #0F172A;
    color: #E2E8F0;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9.5pt;
}
QFrame#TopBar, QFrame#RibbonBar {
    background: #1E293B;
    border-bottom: 1px solid #334155;
}
QFrame#SubBar {
    background: #162033;
    border-bottom: 1px solid #334155;
}
QFrame#Card {
    background: #1E293B;
    border: 1px solid #334155;
    border-radius: 8px;
}
QLabel#BrandTitle { color: #F8FAFC; font-size: 12pt; font-weight: 700; }
QLabel#SectionTitle { color: #F8FAFC; font-size: 11pt; font-weight: 700; }
QLabel#FieldLabel { color: #94A3B8; font-size: 8.5pt; font-weight: 600; }
QLabel#CatalogPill {
    background: #0F172A; color: #93C5FD; border: 1px solid #334155;
    border-radius: 12px; padding: 4px 12px; font-size: 8.5pt; font-weight: 600;
}
QLabel#SessionPill {
    background: #1E3A5F; color: #BFDBFE; border: 1px solid #2563EB;
    border-radius: 12px; padding: 4px 12px; font-size: 8.5pt; font-weight: 600;
}
QLabel#KpiChip, QPushButton#KpiChip {
    background: #0F172A; color: #E2E8F0; border: 1px solid #334155;
    border-radius: 6px; padding: 4px 9px; font-size: 8.5pt; font-weight: 600;
}
QPushButton#KpiChip:hover { border-color: #60A5FA; background: #1E293B; }
QPushButton#KpiChipWarn {
    background: #450A0A; color: #FCA5A5; border: 1px solid #EF4444;
    border-radius: 6px; padding: 4px 9px; font-size: 8.5pt; font-weight: 700;
}
QPushButton#KpiChipWarn:checked, QPushButton#KpiChip:checked {
    background: #DC2626; color: #FFFFFF; border: 2px solid #FCA5A5;
}
QLabel#LocBadge {
    background: #1E3A8A; color: #FFFFFF; border-radius: 6px;
    padding: 5px 12px; font-size: 10.5pt; font-weight: 700;
}
QLineEdit, QComboBox, QDateEdit, QSpinBox {
    background: #0F172A; color: #F1F5F9; border: 1px solid #334155;
    border-radius: 6px; padding: 6px 10px;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus { border: 2px solid #3B82F6; }
QLineEdit#BarcodeInput {
    background: #0B192E; color: #F8FAFC; border: 2px solid #3B82F6;
    border-radius: 6px; padding: 6px 10px; font-size: 10.5pt; font-weight: 600;
}
QLineEdit#BarcodeInput[locked="true"] {
    background: #3B2A0C; border: 2px solid #F59E0B; color: #FDE68A;
}
QComboBox QAbstractItemView {
    background: #1E293B; color: #F1F5F9;
    selection-background-color: #2563EB; selection-color: #FFFFFF;
    border: 1px solid #334155;
}
QPushButton {
    background: #1E293B; color: #E2E8F0; border: 1px solid #334155;
    border-radius: 6px; padding: 6px 12px; font-weight: 600;
}
QPushButton:hover { background: #334155; border-color: #475569; }
QPushButton:disabled { background: #0F172A; color: #475569; border-color: #1E293B; }
QPushButton#PrimaryBtn { background: #2563EB; color: #FFFFFF; border: none; }
QPushButton#PrimaryBtn:hover { background: #1D4ED8; }
QPushButton#SuccessBtn { background: #15803D; color: #FFFFFF; border: none; }
QPushButton#SuccessBtn:hover { background: #166534; }
QPushButton#DangerBtn { background: #B91C1C; color: #FFFFFF; border: none; }
QPushButton#DangerBtn:hover { background: #991B1B; }
QPushButton#SegBtn {
    background: #0F172A; color: #CBD5E1; border: 1px solid #334155;
    border-radius: 6px; padding: 7px 10px;
}
QPushButton#SegBtn:checked { background: #1E3A8A; color: #FFFFFF; border: 1px solid #3B82F6; }
QPushButton#LetterBtn {
    background: #0F172A; color: #E2E8F0; border: 1px solid #334155;
    border-radius: 5px; font-weight: 700;
}
QPushButton#LetterBtn:checked { background: #2563EB; color: #FFFFFF; border: 1px solid #60A5FA; }
QPushButton#LetterBtn:disabled { background: #1E293B; color: #475569; border: 1px dashed #334155; }
QPushButton#InfoBtn, QPushButton#ThemeBtn {
    background: #0F172A; color: #93C5FD; border: 1px solid #334155;
    border-radius: 13px; font-size: 9.5pt; font-weight: 700; padding: 0;
}
QPushButton#InfoBtn:hover, QPushButton#ThemeBtn:hover {
    background: #1E3A5F; border-color: #3B82F6; color: #FFFFFF;
}
QTableView, QTableWidget {
    background: #0F172A; alternate-background-color: #162033;
    color: #E2E8F0; gridline-color: #1E293B; border: none;
    selection-background-color: #1E3A8A; selection-color: #FFFFFF;
}
QHeaderView::section {
    background: #1E293B; color: #CBD5E1; border: none;
    border-right: 1px solid #334155; border-bottom: 1px solid #334155;
    padding: 6px 8px; font-weight: 600; font-size: 8.5pt;
}
QFrame#AlertFrame { border-radius: 6px; padding: 4px 10px; }
QFrame#AlertFrame[level="info"] { background: #1E3A5F; border: 1px solid #2563EB; }
QFrame#AlertFrame[level="success"] { background: #064E3B; border: 1px solid #16A34A; }
QFrame#AlertFrame[level="warning"] { background: #451A03; border: 1px solid #D97706; }
QFrame#AlertFrame[level="danger"] { background: #450A0A; border: 1px solid #DC2626; }
QScrollBar:vertical { background: #0F172A; width: 10px; }
QScrollBar::handle:vertical { background: #334155; border-radius: 4px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #475569; }
"""


class InverScanWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("InverScan")
        self.resize(1320, 820)
        self.setMinimumSize(1024, 640)

        icon_path = core_engine.BUNDLE_DIR / "assets" / "inverscan.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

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
        self._remote_locked: bool = False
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

        # 1. Top Header
        header = QFrame()
        header.setObjectName("TopHeader")
        header.setFixedHeight(50)
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(14, 6, 14, 6)
        h_lay.setSpacing(10)

        logo = QLabel("IS")
        logo.setObjectName("LogoBadge")
        title = QLabel("InverScan")
        title.setObjectName("BrandTitle")

        self.lbl_catalog_pill = QLabel("База: 0 поз.")
        self.lbl_catalog_pill.setObjectName("StatusPill")

        self.lbl_session_pill = QLabel("")
        self.lbl_session_pill.setObjectName("SessionPill")
        self.lbl_session_pill.setVisible(False)

        self.btn_load_data = QPushButton("Загрузить Дата")
        self.btn_load_data.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_load_data.clicked.connect(self._on_import_catalog)

        self.btn_home = QPushButton("Главная")
        self.btn_home.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home.setVisible(False)
        self.btn_home.clicked.connect(self._go_home)

        self.btn_finish = QPushButton("Закончить пересчёт")
        self.btn_finish.setObjectName("ExcelGreen")
        self.btn_finish.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_finish.setVisible(False)
        self.btn_finish.clicked.connect(self._on_finish_session)

        h_lay.addWidget(logo)
        h_lay.addWidget(title)
        h_lay.addWidget(self.lbl_catalog_pill)
        h_lay.addWidget(self.lbl_session_pill)
        h_lay.addStretch(1)
        h_lay.addWidget(self.btn_load_data)
        h_lay.addWidget(self.btn_home)
        h_lay.addWidget(self.btn_finish)

        self.btn_theme = QPushButton("🌙")
        self.btn_theme.setObjectName("ThemeBtn")
        self.btn_theme.setFixedSize(26, 26)
        self.btn_theme.setToolTip("Тёмная / светлая тема")
        self.btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_theme.clicked.connect(self._toggle_dark_mode)
        h_lay.addWidget(self.btn_theme)

        self.btn_about = QPushButton("i")
        self.btn_about.setObjectName("InfoBtn")
        self.btn_about.setFixedSize(26, 26)
        self.btn_about.setToolTip("О программе")
        self.btn_about.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_about.clicked.connect(self._show_about_dialog)
        h_lay.addWidget(self.btn_about)
        self._top_header = header
        self._top_header.installEventFilter(self)
        main_lay.addWidget(header)

        # 2. Non-blocking Alert Banner
        self.alert_frame = QFrame()
        self.alert_frame.setObjectName("AlertBanner")
        self.alert_frame.setProperty("level", "info")
        self.alert_frame.setVisible(False)
        a_lay = QHBoxLayout(self.alert_frame)
        a_lay.setContentsMargins(12, 5, 10, 5)
        self.lbl_alert = QLabel("")
        self.lbl_alert.setWordWrap(True)
        btn_close_alert = QPushButton("✕")
        btn_close_alert.setFixedSize(24, 24)
        btn_close_alert.setStyleSheet("border: none; background: transparent; font-weight: 700;")
        btn_close_alert.clicked.connect(lambda: self.alert_frame.setVisible(False))
        a_lay.addWidget(self.lbl_alert, 1)
        a_lay.addWidget(btn_close_alert)
        main_lay.addWidget(self.alert_frame)

        # 3. Pages Stack (Home / Session)
        self.stack = QStackedWidget()
        main_lay.addWidget(self.stack, 1)

        self.page_home = self._build_home_page()
        self.page_session = self._build_session_page()
        self.stack.addWidget(self.page_home)
        self.stack.addWidget(self.page_session)

    def _build_home_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        root_lay = QVBoxLayout(container)
        root_lay.setContentsMargins(18, 16, 18, 18)
        root_lay.setSpacing(14)

        # Crash Auto-Resume Card
        self.resume_card = QFrame()
        self.resume_card.setObjectName("ResumeCard")
        self.resume_card.setVisible(False)
        r_lay = QHBoxLayout(self.resume_card)
        r_lay.setContentsMargins(14, 10, 14, 10)
        self.lbl_resume_info = QLabel("")
        self.lbl_resume_info.setStyleSheet("color: #1E3A8A; font-weight: 600;")
        self.btn_resume_go = QPushButton("▶ Продолжить")
        self.btn_resume_go.setObjectName("PrimaryBlue")
        self.btn_resume_go.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_resume_go.clicked.connect(self._on_resume_last_session)
        btn_resume_dismiss = QPushButton("Начать новый")
        btn_resume_dismiss.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_resume_dismiss.clicked.connect(lambda: self.resume_card.setVisible(False))
        r_lay.addWidget(self.lbl_resume_info, 1)
        r_lay.addWidget(self.btn_resume_go)
        r_lay.addWidget(btn_resume_dismiss)
        root_lay.addWidget(self.resume_card)

        # Two-column layout: Left = New Session, Right = Recent Sessions
        cols = QHBoxLayout()
        cols.setSpacing(16)

        # --- Left Card: Новый сеанс инвентаризации ---
        left_card = QFrame()
        left_card.setObjectName("Card")
        left_card.setFixedWidth(440)
        l_lay = QVBoxLayout(left_card)
        l_lay.setContentsMargins(16, 14, 16, 16)
        l_lay.setSpacing(9)

        lbl_new = QLabel("Новый сеанс инвентаризации")
        lbl_new.setObjectName("CardTitle")
        l_lay.addWidget(lbl_new)

        l_lay.addWidget(self._field_lbl("Филиал"))
        self.cmb_branch = QComboBox()
        self.cmb_branch.currentTextChanged.connect(self._refresh_taken_letters)
        l_lay.addWidget(self.cmb_branch)

        l_lay.addWidget(self._field_lbl("Сотрудник"))
        self.inp_employee = QLineEdit()
        self.inp_employee.setPlaceholderText("Сотрудник")
        l_lay.addWidget(self.inp_employee)

        l_lay.addWidget(self._field_lbl("Отдел"))
        dept_grid = QGridLayout()
        dept_grid.setSpacing(6)
        self.dept_buttons: Dict[str, QPushButton] = {}
        for i, d_name in enumerate(DEPARTMENTS):
            btn = QPushButton(d_name)
            btn.setObjectName("ToggleBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setChecked(d_name == self.selected_dept)
            btn.clicked.connect(lambda _chk, name=d_name: self._select_dept(name))
            self.dept_buttons[d_name] = btn
            dept_grid.addWidget(btn, i // 2, i % 2)
        l_lay.addLayout(dept_grid)

        l_lay.addWidget(self._field_lbl("Зона"))
        zone_row = QHBoxLayout()
        zone_row.setSpacing(6)
        self.btn_zone_zal = QPushButton("Зал (по стеллажам)")
        self.btn_zone_zal.setObjectName("ToggleBtn")
        self.btn_zone_zal.setCheckable(True)
        self.btn_zone_zal.setChecked(True)
        self.btn_zone_zal.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zone_zal.clicked.connect(lambda: self._select_zone("ZAL"))

        self.btn_zone_sklad = QPushButton("Склад (без стеллажей)")
        self.btn_zone_sklad.setObjectName("ToggleBtn")
        self.btn_zone_sklad.setCheckable(True)
        self.btn_zone_sklad.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zone_sklad.clicked.connect(lambda: self._select_zone("SKLAD"))

        zone_row.addWidget(self.btn_zone_zal, 1)
        zone_row.addWidget(self.btn_zone_sklad, 1)
        l_lay.addLayout(zone_row)

        # Letters Panel (hidden for SKLAD)
        self.zal_panel = QWidget()
        z_lay = QVBoxLayout(self.zal_panel)
        z_lay.setContentsMargins(0, 2, 0, 2)
        z_lay.setSpacing(6)

        z_lay.addWidget(self._field_lbl("Буква локации"))
        letter_grid = QGridLayout()
        letter_grid.setSpacing(4)
        self.letter_buttons: Dict[str, QPushButton] = {}
        for idx, ch in enumerate(LETTERS):
            b = QPushButton(ch)
            b.setObjectName("LetterBtn")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setChecked(ch == self.selected_letter)
            b.clicked.connect(lambda _chk, c=ch: self._select_letter(c))
            self.letter_buttons[ch] = b
            letter_grid.addWidget(b, idx // 9, idx % 9)
        z_lay.addLayout(letter_grid)

        self.lbl_taken_info = QLabel("")
        self.lbl_taken_info.setStyleSheet("color: #B45309; font-size: 8.5pt;")
        self.lbl_taken_info.setWordWrap(True)
        self.lbl_taken_info.setVisible(False)
        z_lay.addWidget(self.lbl_taken_info)

        l_lay.addWidget(self.zal_panel)

        l_lay.addWidget(self._field_lbl("Дата"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setDate(QDate.currentDate())
        l_lay.addWidget(self.date_edit)

        self.btn_start_session = QPushButton("▶ Начать сеанс")
        self.btn_start_session.setObjectName("PrimaryBlue")
        self.btn_start_session.setMinimumHeight(36)
        self.btn_start_session.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start_session.clicked.connect(self._on_create_session)
        l_lay.addSpacing(4)
        l_lay.addWidget(self.btn_start_session)
        l_lay.addStretch(1)

        # --- Right Card: Последние сеансы ---
        right_card = QFrame()
        right_card.setObjectName("Card")
        rt_lay = QVBoxLayout(right_card)
        rt_lay.setContentsMargins(16, 14, 16, 16)
        rt_lay.setSpacing(10)

        lbl_recent = QLabel("Последние сеансы")
        lbl_recent.setObjectName("CardTitle")
        rt_lay.addWidget(lbl_recent)

        self.tbl_recent = QTableWidget(0, 6)
        self.tbl_recent.setHorizontalHeaderLabels(["Филиал / Отдел", "Сотрудник", "Локация", "Шт.", "Дата", ""])
        self.tbl_recent.verticalHeader().setVisible(False)
        self.tbl_recent.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_recent.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tbl_recent.setAlternatingRowColors(True)
        rh = self.tbl_recent.horizontalHeader()
        rh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        rh.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        rh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        rh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        rh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        rh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.tbl_recent.setColumnWidth(1, 130)
        self.tbl_recent.setColumnWidth(2, 85)
        self.tbl_recent.setColumnWidth(3, 70)
        self.tbl_recent.setColumnWidth(4, 92)
        self.tbl_recent.setColumnWidth(5, 118)
        rt_lay.addWidget(self.tbl_recent, 1)

        cols.addWidget(left_card, 0)
        cols.addWidget(right_card, 1)
        root_lay.addLayout(cols, 1)

        scroll.setWidget(container)
        return scroll

    def _build_session_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # 0. Dismissible Admin Message Banner (from InverScan Control)
        self.admin_msg_frame = QFrame()
        self.admin_msg_frame.setStyleSheet(
            "QFrame { background: #FEF2F2; border-bottom: 2px solid #DC2626; }"
        )
        self.admin_msg_frame.setVisible(False)
        am_lay = QHBoxLayout(self.admin_msg_frame)
        am_lay.setContentsMargins(14, 8, 14, 8)
        am_lay.setSpacing(10)
        self.lbl_admin_msg = QLabel("")
        self.lbl_admin_msg.setWordWrap(True)
        self.lbl_admin_msg.setStyleSheet("color: #991B1B; font-size: 10.5pt; font-weight: 700; border: none;")
        self.btn_close_admin_msg = QPushButton("✕")
        self.btn_close_admin_msg.setFixedSize(28, 28)
        self.btn_close_admin_msg.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close_admin_msg.setToolTip("Закрыть сообщение")
        self.btn_close_admin_msg.setStyleSheet(
            "QPushButton { background: #DC2626; color: #FFFFFF; border: none; border-radius: 6px; font-weight: 800; }"
            "QPushButton:hover { background: #B91C1C; }"
        )
        self.btn_close_admin_msg.clicked.connect(self._dismiss_admin_msg)
        am_lay.addWidget(self.lbl_admin_msg, 1)
        am_lay.addWidget(self.btn_close_admin_msg)
        lay.addWidget(self.admin_msg_frame)

        # 1. Office Ribbon Toolbar
        ribbon = QFrame()
        ribbon.setObjectName("RibbonBar")
        r_lay = QHBoxLayout(ribbon)
        r_lay.setContentsMargins(12, 8, 12, 8)
        r_lay.setSpacing(8)

        self.lbl_loc_badge = QLabel("A-1")
        self.lbl_loc_badge.setObjectName("LocBadge")

        self.btn_prev_loc = QPushButton("◀ Пред. локация")
        self.btn_prev_loc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev_loc.clicked.connect(lambda: self._change_loc("prev"))

        self.btn_next_loc = QPushButton("След. локация (A-2) ▶")
        self.btn_next_loc.setObjectName("PrimaryBlue")
        self.btn_next_loc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next_loc.clicked.connect(lambda: self._change_loc("next"))

        self.btn_toggle_zone = QPushButton("На склад")
        self.btn_toggle_zone.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_zone.clicked.connect(self._on_toggle_zone)

        # Separator
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.VLine)
        sep1.setStyleSheet("color: #CBD5E1;")

        self.inp_barcode = BarcodeLineEdit()
        self.inp_barcode.setObjectName("BarcodeInput")
        self.inp_barcode.setPlaceholderText("Штрихкод")
        self.inp_barcode.setMinimumWidth(210)
        self.inp_barcode.setMaximumWidth(270)
        self.inp_barcode.returnPressed.connect(self._on_scan_barcode)
        self.inp_barcode.jump_to_last_qty.connect(self._jump_to_last_qty)
        self.inp_barcode.jump_to_table.connect(self._jump_to_table_bottom)
        self.inp_barcode.paste_bulk.connect(self._on_bulk_paste)
        self.inp_barcode.escape_pressed.connect(self._unlock_and_focus_barcode)
        self.inp_barcode.clicked_unlock.connect(self.table_view_clear_if_locked)
        self.inp_barcode.undo_requested.connect(self._on_undo)

        self.inp_article = QLineEdit()
        self.inp_article.setPlaceholderText("Артикул")
        self.inp_article.setFixedWidth(135)
        self.inp_article.returnPressed.connect(self._on_scan_article)

        # Right KPI Chips
        self.kpi_qty = QLabel("Шт: 0")
        self.kpi_qty.setObjectName("KpiChip")
        self.kpi_rows = QLabel("Строк: 0")
        self.kpi_rows.setObjectName("KpiChip")
        self.kpi_unk = QPushButton("Неизв: 0")
        self.kpi_unk.setObjectName("KpiChip")
        self.kpi_unk.setCheckable(True)
        self.kpi_unk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.kpi_unk.setToolTip("Нажмите, чтобы показать только неизвестные товары")
        self.kpi_unk.clicked.connect(self._on_toggle_unknown_filter)
        self.kpi_lsp = QLabel("LSP: 0")
        self.kpi_lsp.setObjectName("KpiChip")

        r_lay.addWidget(self.lbl_loc_badge)
        r_lay.addWidget(self.btn_prev_loc)
        r_lay.addWidget(self.btn_next_loc)
        r_lay.addWidget(self.btn_toggle_zone)
        r_lay.addWidget(sep1)
        r_lay.addWidget(self.inp_barcode)
        r_lay.addWidget(self.inp_article)
        r_lay.addStretch(1)
        r_lay.addWidget(self.kpi_qty)
        r_lay.addWidget(self.kpi_rows)
        r_lay.addWidget(self.kpi_unk)
        r_lay.addWidget(self.kpi_lsp)
        self._ribbon_bar = ribbon
        self._ribbon_bar.installEventFilter(self)
        lay.addWidget(ribbon)

        # 2. Sub-bar (Status + Bulk Delete + Filters + Search)
        sub = QFrame()
        sub.setObjectName("SubBar")
        s_lay = QHBoxLayout(sub)
        s_lay.setContentsMargins(12, 5, 12, 5)
        s_lay.setSpacing(8)

        self.lbl_scan_status = QLabel("Готов к сканированию")
        self.lbl_scan_status.setStyleSheet("color: #334155; font-size: 8.5pt; font-weight: 600;")

        self.btn_bulk_del = QPushButton("Удалить (0)")
        self.btn_bulk_del.setObjectName("DangerBtn")
        self.btn_bulk_del.setVisible(False)
        self.btn_bulk_del.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_bulk_del.clicked.connect(self._on_bulk_delete_btn)

        self.cmb_filter_loc = QComboBox()
        self.cmb_filter_loc.setFixedWidth(120)
        self.cmb_filter_loc.addItem("Все локации", "")
        self.cmb_filter_loc.currentIndexChanged.connect(self._apply_filters)

        self.cmb_filter_dept = QComboBox()
        self.cmb_filter_dept.setFixedWidth(155)
        self.cmb_filter_dept.addItem("Все отделы", "")
        self.cmb_filter_dept.currentIndexChanged.connect(self._apply_filters)

        self.inp_search = QLineEdit()
        self.inp_search.setPlaceholderText("Поиск")
        self.inp_search.setFixedWidth(185)
        self.inp_search.textChanged.connect(self._apply_filters)

        btn_clear_search = QPushButton("✕")
        btn_clear_search.setFixedWidth(28)
        btn_clear_search.setToolTip("Сбросить фильтры")
        btn_clear_search.clicked.connect(self._clear_filters)

        s_lay.addWidget(self.lbl_scan_status, 1)
        s_lay.addWidget(self.btn_bulk_del)
        s_lay.addWidget(self.cmb_filter_loc)
        s_lay.addWidget(self.cmb_filter_dept)
        s_lay.addWidget(self.inp_search)
        s_lay.addWidget(btn_clear_search)
        self._sub_bar = sub
        self._sub_bar.installEventFilter(self)
        lay.addWidget(sub)

        # 2.5 Live Last-Scan Banner (280ms flash + Consecutive Streak Counter)
        self.live_banner = LiveScanBanner(self)
        self.live_banner.undo_clicked.connect(self._on_undo)
        lay.addWidget(self.live_banner)

        # 3. Main Virtualized Excel Grid
        self.scan_model = ScanTableModel(self)
        self.table_view = ExcelScanTableView(self.scan_model, self)
        self.table_view.qty_committed.connect(self._on_qty_committed)
        self.table_view.qty_scanner_aborted.connect(self._on_qty_scanner_aborted)
        self.table_view.paste_requested.connect(self._on_bulk_paste)
        self.table_view.delete_requested.connect(self._on_delete_item_ids)
        self.table_view.selection_state_changed.connect(self._on_table_selection_changed)
        self.table_view.status_hint.connect(lambda msg: self._set_scan_status(msg, "#1D4ED8"))
        self.table_view.return_to_barcode.connect(self._unlock_and_focus_barcode)
        self.table_view.forward_char_to_barcode.connect(self._on_forward_char_to_barcode)
        self.table_view.undo_requested.connect(self._on_undo)
        self.table_view.horizontalHeader().sectionClicked.connect(lambda _idx: self._unlock_and_focus_barcode())
        lay.addWidget(self.table_view, 1)

        return page

    def _field_lbl(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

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

    def _set_scan_status(self, msg: str, color: str = "#334155") -> None:
        self.lbl_scan_status.setText(msg)
        self.lbl_scan_status.setStyleSheet(f"color: {color}; font-size: 8.5pt; font-weight: 600;")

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

    # =========================================================================
    # Silent Background Sync (NO UI Restart, NO Focus Steal!)
    # =========================================================================
    def _run_silent_sync(self, timeout_version: int = 18) -> None:
        if self._sync_in_progress:
            return
        self._sync_in_progress = True

        def _done(res: dict) -> None:
            self._sync_in_progress = False
            self._apply_sync_result(res)

        def _err(_e: str) -> None:
            self._sync_in_progress = False

        self._start_worker(core_engine.sync_from_bot, _done, _err, timeout_version=timeout_version)

    def _dismiss_admin_msg(self) -> None:
        self._last_dismissed_msg_id = max(self._last_dismissed_msg_id, self._current_admin_msg_id)
        self.admin_msg_frame.setVisible(False)
        if self.current_session and self.stack.currentWidget() == self.page_session and not self._remote_locked:
            self.inp_barcode.setFocus()

    def _set_remote_locked(self, locked: bool) -> None:
        self._remote_locked = bool(locked)
        if locked:
            try:
                self.table_view._close_inline_editor(commit=False)
            except Exception:
                pass
        enabled = not locked
        for w in (
            self.inp_barcode,
            self.inp_article,
            self.btn_finish,
            self.btn_bulk_del,
            self.btn_prev_loc,
            self.btn_next_loc,
            self.btn_toggle_zone,
            self.table_view,
        ):
            try:
                w.setEnabled(enabled)
            except Exception:
                pass
        try:
            self.scan_banner.set_undo_enabled(enabled and bool(self._undo_stack), len(self._undo_stack))
        except Exception:
            pass
        if locked:
            self._show_alert("🔒 Сеанс заблокирован старшим аудитором — любые изменения отключены.", "danger", auto_hide_ms=0)
            self._set_scan_status("🔒 Сеанс заблокирован старшим аудитором", "#B91C1C")
        else:
            if self.alert_frame.isVisible() and "заблокирован" in self.lbl_alert.text():
                self.alert_frame.setVisible(False)
            self._update_location_controls()
            self._set_scan_status("Готов к сканированию")
            if self.current_session and self.stack.currentWidget() == self.page_session:
                self.inp_barcode.setFocus()

    def _run_forced_upload(self) -> None:
        if not self.current_session or self._force_uploading:
            return
        self._force_uploading = True
        sid = self.current_session["session_id"]

        def _ok(_res: dict) -> None:
            self._force_uploading = False
            self._set_scan_status("✅ Сеанс автоматически загружен в бот (по команде контроля)", "#15803D")

        def _err(_e: str) -> None:
            self._force_uploading = False

        self._start_worker(core_engine.finish_session, _ok, _err, sid)

    def _run_live_heartbeat(self) -> None:
        if not self.current_session or self._live_sync_in_progress:
            return
        sid = self.current_session["session_id"]
        all_items = self.scan_model.all_items()
        full_replace = (self._synced_session_id != sid)

        cur_sigs: Dict[int, Tuple[float, str, str]] = {}
        upserts: List[dict] = []
        for it in all_items:
            iid = int(it["id"])
            sig = (float(it.get("quantity") or 1.0), str(it.get("location") or ""), str(it.get("barcode") or ""))
            cur_sigs[iid] = sig
            if full_replace or self._synced_item_sigs.get(iid) != sig:
                upserts.append({
                    "id": iid,
                    "location": it.get("location") or "",
                    "barcode": it.get("barcode") or "",
                    "article": it.get("article") or "",
                    "product_name": it.get("product_name") or "",
                    "department": it.get("department") or "",
                    "quantity": float(it.get("quantity") or 1.0),
                    "is_known": int(it.get("is_known") or 0),
                })
        deleted_ids = [] if full_replace else [iid for iid in self._synced_item_sigs if iid not in cur_sigs]

        self._live_sync_in_progress = True

        def _ok(res: dict) -> None:
            self._live_sync_in_progress = False
            if not isinstance(res, dict):
                return
            self._synced_session_id = sid
            self._synced_item_sigs = cur_sigs
            if res.get("deleted"):
                try:
                    core_engine.delete_session(sid)
                except Exception:
                    pass
                self._go_home()
                self._show_alert("🧹 Сеанс закрыт и очищен старшим аудитором.", "warning")
                return
            locked = bool(res.get("locked", False))
            if locked != self._remote_locked:
                self._set_remote_locked(locked)
            if res.get("force_upload") and not self._force_uploading:
                self._run_forced_upload()
            a_msg = str(res.get("admin_msg") or "").strip()
            a_mid = int(res.get("admin_msg_id") or 0)
            if a_msg and a_mid > self._last_dismissed_msg_id and a_mid != self._current_admin_msg_id:
                self._current_admin_msg_id = a_mid
                self.lbl_admin_msg.setText(f"💬 Сообщение от старшего аудитора: {a_msg}")
                self.admin_msg_frame.setVisible(True)
                try:
                    QApplication.beep()
                except Exception:
                    pass

        def _err(_e: str) -> None:
            self._live_sync_in_progress = False

        self._start_worker(
            core_engine.send_live_heartbeat,
            _ok,
            _err,
            sid,
            upserts,
            deleted_ids,
            self._last_scan_ts,
            full_replace,
        )

    def _refresh_open_session_items(self) -> None:
        if not self.current_session:
            return
        try:
            sess, items = core_engine.get_session(self.current_session["session_id"])
            self.current_session = sess
            self.scan_model.set_items(items)
            self._refresh_filter_dropdowns()
            self._update_kpis()
            self._update_live_banner(animate=False)
        except Exception:
            pass

    def _apply_sync_result(self, res: dict) -> None:
        if not isinstance(res, dict):
            return
        status = res.get("status", "offline")
        changed_any = (
            status == "updated"
            or res.get("branches_changed")
            or (res.get("cleared_count") or 0) > 0
        )
        if changed_any:
            self._reload_meta_ui(preserve_selection=True)
            if status == "updated":
                self._refresh_open_session_items()
                resolved = int(res.get("resolved_unknowns") or 0)
                extra = f" (распознано неизвестных: {resolved})" if resolved > 0 else ""
                self._show_alert(
                    f"База товаров автоматически обновлена из бота: {res.get('count', 0):,} поз.{extra}".replace(",", " "),
                    "success",
                )
            elif (res.get("cleared_count") or 0) > 0:
                if self.current_session:
                    # Проверяем, не был ли текущий открытый сеанс очищен в боте
                    try:
                        core_engine.get_session(self.current_session["session_id"])
                    except Exception:
                        self.current_session = None
                        self._go_home()
                        self._show_alert("Сеансы были очищены в боте — локальный список обновлён.", "warning")
                else:
                    self._show_alert("Сеансы были очищены в боте — список обновлён.", "info")
        elif not self.current_session and self.stack.currentWidget() is self.page_home:
            # Живое обновление занятых букв A–Z в реальном времени без перезапуска
            self._refresh_taken_letters()

    # =========================================================================
    # Home Screen Logic
    # =========================================================================
    def _reload_meta_ui(self, preserve_selection: bool = False) -> None:
        self.meta = core_engine.get_meta()
        cnt = self.meta.get("product_count", 0)
        upd = self.meta.get("last_catalog_update", "")
        pill_txt = f"База: {cnt:,} поз.".replace(",", " ")
        if upd:
            pill_txt += f" ({upd})"
        self.lbl_catalog_pill.setText(pill_txt)

        # Preserve selected branch during silent sync
        prev_branch = self.cmb_branch.currentText() if preserve_selection else ""
        self.cmb_branch.blockSignals(True)
        self.cmb_branch.clear()
        branches = self.meta.get("branches") or []
        self.cmb_branch.addItems(branches)
        if prev_branch and prev_branch in branches:
            self.cmb_branch.setCurrentText(prev_branch)
        self.cmb_branch.blockSignals(False)

        # Populate recent sessions table
        sessions = self.meta.get("recent_sessions") or []
        self.tbl_recent.setRowCount(0)
        for s in sessions:
            r = self.tbl_recent.rowCount()
            self.tbl_recent.insertRow(r)
            self.tbl_recent.setRowHeight(r, 34)
            br_dept = f"{s.get('branch', '')}  •  {s.get('target_dept') or 'Все отделы'}"
            self.tbl_recent.setItem(r, 0, QTableWidgetItem(br_dept))
            self.tbl_recent.setItem(r, 1, QTableWidgetItem(s.get("employee", "")))
            it_loc = QTableWidgetItem(s.get("shelf", ""))
            it_loc.setTextAlignment(int(Qt.AlignmentFlag.AlignCenter))
            self.tbl_recent.setItem(r, 2, it_loc)
            it_qty = QTableWidgetItem(fmt_qty(s.get("total_qty", 0)))
            it_qty.setTextAlignment(int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter))
            self.tbl_recent.setItem(r, 3, it_qty)
            it_dt = QTableWidgetItem(s.get("scan_date", ""))
            it_dt.setTextAlignment(int(Qt.AlignmentFlag.AlignCenter))
            self.tbl_recent.setItem(r, 4, it_dt)

            act_w = QWidget()
            act_l = QHBoxLayout(act_w)
            act_l.setContentsMargins(4, 2, 4, 2)
            act_l.setSpacing(4)
            btn_open = QPushButton("Открыть")
            btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_open.clicked.connect(lambda _c, sid=s["session_id"]: self._open_session(sid))
            act_l.addWidget(btn_open)
            self.tbl_recent.setCellWidget(r, 5, act_w)

        # Crash Auto-Resume Banner (only on Home screen)
        last_sid = self.meta.get("last_session_id", "")
        if not self.current_session and last_sid:
            match = next((s for s in sessions if s["session_id"] == last_sid), None)
            if match:
                self.lbl_resume_info.setText(
                    f"Найден последний сеанс: {match.get('branch')} • {match.get('employee')} • "
                    f"{match.get('shelf')} ({fmt_qty(match.get('total_qty', 0))} шт.)"
                )
                self.resume_card.setVisible(True)
            else:
                self.resume_card.setVisible(False)
        else:
            self.resume_card.setVisible(False)

        if not self.current_session:
            self._refresh_taken_letters()

    def _select_dept(self, dept_name: str) -> None:
        self.selected_dept = dept_name
        for name, btn in self.dept_buttons.items():
            btn.setChecked(name == dept_name)
        self._refresh_taken_letters()

    def _select_zone(self, zone: str) -> None:
        self.selected_zone = zone
        self.btn_zone_zal.setChecked(zone == "ZAL")
        self.btn_zone_sklad.setChecked(zone == "SKLAD")

    def _select_letter(self, ch: str) -> None:
        if ch in self.taken_letters_map:
            return
        self.selected_letter = ch
        for c, btn in self.letter_buttons.items():
            btn.setChecked(c == ch)

    def _refresh_taken_letters(self) -> None:
        branch = self.cmb_branch.currentText().strip()
        dept = self.selected_dept
        if not branch:
            return

        def _done(taken_list: List[dict]) -> None:
            self.taken_letters_map = {
                str(it.get("letter", "")).upper(): str(it.get("employee", ""))
                for it in (taken_list or [])
                if it.get("letter")
            }
            for ch, btn in self.letter_buttons.items():
                is_taken = ch in self.taken_letters_map
                btn.setProperty("taken", "true" if is_taken else "false")
                btn.setEnabled(not is_taken)
                btn.setToolTip(f"Занято: {self.taken_letters_map[ch]}" if is_taken else f"Буква {ch}")
                btn.style().unpolish(btn)
                btn.style().polish(btn)

            if self.selected_letter in self.taken_letters_map:
                free = next((c for c in LETTERS if c not in self.taken_letters_map), "")
                self.selected_letter = free
            for ch, btn in self.letter_buttons.items():
                btn.setChecked(ch == self.selected_letter and ch not in self.taken_letters_map)

            if self.taken_letters_map:
                parts = [f"{k} ({v})" if v else k for k, v in sorted(self.taken_letters_map.items())]
                self.lbl_taken_info.setText("Занятые буквы: " + ", ".join(parts))
                self.lbl_taken_info.setVisible(True)
            else:
                self.lbl_taken_info.setVisible(False)

        self._start_worker(core_engine.get_taken_letters, _done, None, branch, dept)

    def _on_create_session(self) -> None:
        branch = self.cmb_branch.currentText().strip()
        emp = self.inp_employee.text().strip()
        if not branch:
            self._show_alert("Выберите филиал.", "warning")
            return
        if not emp:
            self._show_alert("Введите имя сотрудника.", "warning")
            self.inp_employee.setFocus()
            return
        if not self.selected_letter:
            self._show_alert("Выберите свободную букву локации.", "danger")
            return

        sdate = self.date_edit.date().toString("yyyy-MM-dd")
        self.btn_start_session.setEnabled(False)
        self.btn_start_session.setText("Запуск...")

        def _ok(sess: dict) -> None:
            self.btn_start_session.setEnabled(True)
            self.btn_start_session.setText("▶ Начать сеанс")
            self._open_session(sess["session_id"])

        def _err(err: str) -> None:
            self.btn_start_session.setEnabled(True)
            self.btn_start_session.setText("▶ Начать сеанс")
            self._show_alert(err, "danger")
            self._refresh_taken_letters()

        self._start_worker(
            core_engine.create_session,
            _ok,
            _err,
            branch=branch,
            employee=emp,
            target_dept=self.selected_dept,
            zone=self.selected_zone,
            loc_prefix=self.selected_letter,
            loc_num=1,
            scan_date=sdate,
        )

    def _on_resume_last_session(self) -> None:
        sid = self.meta.get("last_session_id", "")
        if sid:
            self._open_session(sid)

    def _on_delete_session(self, session_id: str, emp: str) -> None:
        ans = QMessageBox.question(
            self,
            "Удаление сеанса",
            f"Удалить сеанс сотрудника «{emp}»?\nДанные будут удалены с ПК и из активного списка в боте, а его буква освободится.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return

        def _ok(_res: Any) -> None:
            self._show_alert("Сеанс удалён, буква освобождена.", "info")
            self._reload_meta_ui(preserve_selection=True)

        self._start_worker(core_engine.delete_session, _ok, lambda e: self._show_alert(e, "danger"), session_id)

    def _on_import_catalog(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите файл Дата.xlsx или CSV",
            str(Path.home() / "Downloads"),
            "Excel / CSV (*.xlsx *.xls *.csv)",
        )
        if not path_str:
            return
        self.btn_load_data.setEnabled(False)
        self.btn_load_data.setText("Загрузка...")
        self._show_alert("Импорт базы товаров...", "info", auto_hide_ms=0)

        def _ok(total: int) -> None:
            self.btn_load_data.setEnabled(True)
            self.btn_load_data.setText("Загрузить Дата")
            self._reload_meta_ui(preserve_selection=True)
            self._refresh_open_session_items()
            self._show_alert(f"База товаров загружена: {total:,} поз. Неизвестные строки перепроверены.".replace(",", " "), "success")

        def _err(err: str) -> None:
            self.btn_load_data.setEnabled(True)
            self.btn_load_data.setText("Загрузить Дата")
            self._show_alert(f"Ошибка загрузки файла: {err}", "danger")

        self._start_worker(core_engine.import_catalog_file, _ok, _err, Path(path_str))

    # =========================================================================
    # Active Session Screen Logic
    # =========================================================================
    def _open_session(self, session_id: str) -> None:
        try:
            sess, items = core_engine.get_session(session_id)
        except Exception as exc:
            self._show_alert(str(exc), "danger")
            self._reload_meta_ui(preserve_selection=True)
            return

        self.current_session = sess
        self.scan_model.set_target_dept(sess.get("target_dept") or "Все отделы")
        self._clear_filters(silent=True)
        self.scan_model.set_items(items)

        self.lbl_session_pill.setText(
            f"{sess['branch']}  •  {sess.get('target_dept') or 'Все отделы'}  •  {sess['employee']}"
        )
        self.lbl_session_pill.setVisible(True)
        self.btn_home.setVisible(True)
        self.btn_finish.setVisible(True)

        self._update_location_controls()
        self._refresh_filter_dropdowns()
        self._update_kpis()

        self._undo_stack.clear()
        self._remote_locked = False
        self._force_uploading = False
        self._synced_session_id = None
        self._synced_item_sigs = {}
        self._set_remote_locked(False)
        self._update_live_banner(animate=False)
        QTimer.singleShot(800, self._run_live_heartbeat)
        self.stack.setCurrentWidget(self.page_session)
        self._scroll_to_bottom()
        self._set_scan_status("Готов к сканированию")
        self.inp_barcode.setFocus()

    def _go_home(self) -> None:
        self.current_session = None
        self._undo_stack.clear()
        self.live_banner.set_idle()
        self.live_banner.set_undo_enabled(False, 0)
        self.lbl_session_pill.setVisible(False)
        self.btn_home.setVisible(False)
        self.btn_finish.setVisible(False)
        self.stack.setCurrentWidget(self.page_home)
        self._reload_meta_ui(preserve_selection=True)

    def _update_location_controls(self) -> None:
        if not self.current_session:
            return
        zone = (self.current_session.get("zone") or "ZAL").upper()
        shelf = self.current_session.get("shelf") or "A-1"
        prefix = self.current_session.get("loc_prefix") or "A"
        num = int(self.current_session.get("loc_num") or 1)

        self.lbl_loc_badge.setText(shelf)
        if zone == "SKLAD":
            self.btn_prev_loc.setEnabled(False)
            self.btn_next_loc.setEnabled(False)
            self.btn_next_loc.setText("След. локация ▶")
            self.btn_toggle_zone.setText("В зал")
        else:
            self.btn_prev_loc.setEnabled(num > 1)
            self.btn_next_loc.setEnabled(True)
            self.btn_next_loc.setText(f"След. локация ({prefix}-{num + 1}) ▶")
            self.btn_toggle_zone.setText("На склад")

    def _change_loc(self, action: str, prefix: Optional[str] = None) -> None:
        if self._remote_locked:
            return
        if not self.current_session:
            return
        try:
            res = core_engine.change_location(self.current_session["session_id"], action, prefix)
            self.current_session.update(res)
            self._update_location_controls()
            self._set_scan_status(f"Текущая локация: {res['shelf']}", "#1D4ED8")
            self.inp_barcode.setFocus()
        except Exception as exc:
            self._show_alert(str(exc), "warning")

    def _on_toggle_zone(self) -> None:
        if self._remote_locked:
            return
        if not self.current_session:
            return
        zone = (self.current_session.get("zone") or "ZAL").upper()
        if zone == "SKLAD":
            pref = (self.current_session.get("loc_prefix") or "").strip()
            if not pref:
                pref = "A"
            self._change_loc("zal", pref)
        else:
            self._change_loc("sklad")

    def _on_shortcut_f2(self) -> None:
        if self.stack.currentWidget() is self.page_session and self.current_session:
            if (self.current_session.get("zone") or "ZAL").upper() == "ZAL":
                self._change_loc("next")

    def _on_shortcut_search(self) -> None:
        if self.stack.currentWidget() is self.page_session:
            self.inp_search.setFocus()
            self.inp_search.selectAll()

    def eventFilter(self, obj, event) -> bool:
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and hasattr(self, "stack")
            and self.stack.currentWidget() is self.page_session
            and obj in (getattr(self, "_top_header", None), getattr(self, "_ribbon_bar", None), getattr(self, "_sub_bar", None))
        ):
            self._unlock_and_focus_barcode()
        return super().eventFilter(obj, event)

    def _on_forward_char_to_barcode(self, ch: str) -> None:
        self.table_view.clear_excel_selection()
        self.inp_barcode.setFocus()
        self.inp_barcode.setText(self.inp_barcode.text() + ch)
        self.inp_barcode.setCursorPosition(len(self.inp_barcode.text()))

    def table_view_clear_if_locked(self) -> None:
        if hasattr(self, "table_view"):
            self.table_view.clear_excel_selection()
            self._set_barcode_locked_visual(False)
            self._set_scan_status("Готов к сканированию")

    def _set_barcode_locked_visual(self, locked: bool) -> None:
        self.inp_barcode.setProperty("locked", "true" if locked else "false")
        self.inp_barcode.setPlaceholderText("Заблокировано (Esc или клик)" if locked else "Штрихкод")
        self.inp_barcode.style().unpolish(self.inp_barcode)
        self.inp_barcode.style().polish(self.inp_barcode)

    def _unlock_and_focus_barcode(self) -> None:
        if self.stack.currentWidget() is self.page_session:
            self.table_view.clear_excel_selection()
            self.inp_barcode.setFocus()
            self.inp_barcode.selectAll()

    def _scroll_to_bottom(self) -> None:
        real_n = self.scan_model.real_row_count()
        if real_n > 0:
            # Прокручиваем до последнего спейсера, чтобы под последней строкой всегда было 70px воздуха
            last_vis = self.scan_model.index(self.scan_model.rowCount() - 1, COL_BC)
            self.table_view.scrollTo(last_vis, QAbstractItemView.ScrollHint.PositionAtBottom)

    def _jump_to_last_qty(self) -> None:
        if self._remote_locked:
            return
        real_n = self.scan_model.real_row_count()
        if real_n > 0:
            self.table_view.setFocus()
            self.table_view.focus_cell(real_n - 1, COL_QTY, select=True)

    def _jump_to_table_bottom(self) -> None:
        real_n = self.scan_model.real_row_count()
        if real_n > 0:
            self.table_view.setFocus()
            self.table_view.focus_cell(real_n - 1, COL_BC, select=True)

    # --- Scanning & Editing ---
    def _on_scan_barcode(self) -> None:
        if not self.current_session:
            return
        raw = self.inp_barcode.text().strip()
        self.inp_barcode.clear()
        if not raw:
            return

        if self._remote_locked:
            self.audio.play_locked()
            self._set_scan_status("🔒 Сеанс временно заблокирован старшим аудитором", "#B91C1C")
            return

        # Если выделено >1 ячеек — сканер заблокирован (защита от случайного ввода)
        if self.table_view.is_scanner_locked():
            self.audio.play_locked()
            self._set_scan_status("Сканер заблокирован (выделено несколько ячеек). Нажмите Esc.", "#B91C1C")
            return

        # Быстрое изменение кол-ва последней строки: *24 + Enter
        if raw.startswith("*"):
            val = core_engine.to_float(raw[1:], -1.0)
            real_n = self.scan_model.real_row_count()
            if val > 0 and real_n > 0:
                last_item = self.scan_model.item_at(real_n - 1)
                if last_item:
                    self._on_qty_committed(last_item["id"], val, 0)
                    return
            self.audio.play_error()
            self._set_scan_status("Неверное количество после *", "#B91C1C")
            return

        try:
            item, via = core_engine.add_scan(self.current_session["session_id"], raw, 1.0)
        except Exception as exc:
            self.audio.play_error()
            self._set_scan_status(str(exc), "#B91C1C")
            return

        self.scan_model.append_item(item)
        self._last_scan_ts = time.time()
        self._push_undo({"type": "add", "items": [dict(item)]})
        if self._has_active_filters():
            self._clear_filters(silent=False)
        self._add_filter_dropdown_item(item)
        self._update_kpis_incremental(item)
        self._update_live_banner(animate=True)
        self._scroll_to_bottom()
        self._schedule_smart_sync()

        if item["is_known"]:
            self.audio.play_ok()
            is_mis = core_engine.is_dept_mismatch(
                self.current_session.get("target_dept", ""), item.get("department", ""), True
            )
            if is_mis:
                self._set_scan_status(
                    f"Другой отдел ({item.get('department', '')}): {item['product_name']}", "#92400E"
                )
            else:
                tag = " [QR]" if via == "qr" else ""
                self._set_scan_status(f"OK{tag}: {item['product_name']}", "#15803D")
        else:
            self.audio.play_error()
            self._set_scan_status(f"НЕИЗВЕСТНЫЙ ТОВАР: {item['barcode']}", "#B91C1C")

        self.inp_barcode.setFocus()

    def _on_scan_article(self) -> None:
        if self._remote_locked:
            self._show_alert('🔒 Сеанс заблокирован старшим аудитором.', 'danger')
            return
        if not self.current_session:
            return
        art = self.inp_article.text().strip()
        self.inp_article.clear()
        if not art:
            self.inp_barcode.setFocus()
            return
        try:
            item = core_engine.add_scan_by_article(self.current_session["session_id"], art, 1.0)
        except Exception as exc:
            self.audio.play_error()
            self._set_scan_status(str(exc), "#B91C1C")
            self.inp_article.setFocus()
            return

        self.scan_model.append_item(item)
        self._last_scan_ts = time.time()
        self._push_undo({"type": "add", "items": [dict(item)]})
        if self._has_active_filters():
            self._clear_filters(silent=False)
        self._add_filter_dropdown_item(item)
        self._update_kpis_incremental(item)
        self._update_live_banner(animate=True)
        self._scroll_to_bottom()
        self._schedule_smart_sync()
        self.audio.play_ok()
        self._set_scan_status(f"По артикулу: {item['product_name']}", "#15803D")
        self.inp_barcode.setFocus()

    def _on_bulk_paste(self, clip_text: str) -> None:
        if not self.current_session:
            return
        pairs = parse_clipboard_pairs(clip_text)
        if not pairs:
            return
        try:
            created, unk = core_engine.add_scan_bulk(self.current_session["session_id"], pairs)
        except Exception as exc:
            self.audio.play_error()
            self._show_alert(str(exc), "danger")
            return

        self.scan_model.append_items_bulk(created)
        if created:
            self._push_undo({"type": "add", "items": [dict(x) for x in created]})
            self._schedule_smart_sync()
        self._refresh_filter_dropdowns()
        self._update_kpis()
        self._update_live_banner(animate=True)
        self._scroll_to_bottom()
        if unk > 0:
            self.audio.play_error()
            self._set_scan_status(f"Вставлено строк: {len(created)} (неизвестных: {unk})", "#B91C1C")
        else:
            self.audio.play_ok()
            self._set_scan_status(f"Вставлено строк: {len(created)}", "#15803D")
        self.inp_barcode.setFocus()

    def _on_qty_committed(self, item_id: int, new_qty: float, move_dir: int) -> None:
        if self._remote_locked:
            return
        if not self.current_session:
            return
        old_qty = None
        for it in self.scan_model.all_items():
            if it["id"] == item_id:
                old_qty = float(it.get("quantity") or 1.0)
                break
        try:
            saved = core_engine.update_scan_qty(self.current_session["session_id"], item_id, new_qty)
        except Exception as exc:
            self.audio.play_error()
            self._set_scan_status(str(exc), "#B91C1C")
            return

        row_idx = self.scan_model.update_item_qty(item_id, saved)
        if old_qty is not None and abs(old_qty - saved) > 1e-9:
            self._push_undo({"type": "qty", "item_id": item_id, "old_qty": old_qty, "new_qty": saved})
        self._update_kpis()
        self._update_live_banner(animate=False)
        self._set_scan_status(f"Количество обновлено: {fmt_qty(saved)}", "#15803D")

        if move_dir == 0:
            self.table_view.clear_excel_selection()
            self.inp_barcode.setFocus()
        elif move_dir in (-1, 1) and row_idx is not None:
            self.table_view.setFocus()
            self.table_view.focus_cell(row_idx + move_dir, COL_QTY, select=True)

    def _on_table_selection_changed(self, cell_count: int, is_locked: bool) -> None:
        ids = self.table_view.selected_row_ids()
        if len(ids) > 0:
            self.btn_bulk_del.setText(f"Удалить ({len(ids)})")
            self.btn_bulk_del.setVisible(True)
        else:
            self.btn_bulk_del.setVisible(False)

        self._set_barcode_locked_visual(is_locked)
        if is_locked:
            self._set_scan_status(
                f"Выделено ячеек: {cell_count} (Ctrl+C — копировать, Delete — удалить, Esc или клик в Штрихкод — разблокировать)",
                "#B45309",
            )
        elif cell_count == 1:
            self._set_scan_status("Готов к сканированию")

    def _on_bulk_delete_btn(self) -> None:
        if self._remote_locked:
            return
        ids = self.table_view.selected_row_ids()
        if ids:
            self._on_delete_item_ids(ids)

    def _on_delete_item_ids(self, ids: List[int]) -> None:
        if self._remote_locked:
            return
        if not self.current_session or not ids:
            return
        if len(ids) > 1:
            ans = QMessageBox.question(
                self,
                "Удалить строки",
                f"Удалить выбранные строки ({len(ids)} шт.)?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return

        id_set = set(ids)
        deleted_snapshots = [dict(it) for it in self.scan_model.all_items() if it["id"] in id_set]
        core_engine.delete_scan_items(self.current_session["session_id"], ids)
        self.scan_model.remove_item_ids(id_set)
        if deleted_snapshots:
            self._push_undo({"type": "delete", "items": deleted_snapshots})
        self.table_view.clear_excel_selection()
        self._refresh_filter_dropdowns()
        self._update_kpis()
        self._update_live_banner(animate=False)
        self._set_scan_status(f"Удалено строк: {len(ids)} (Ctrl+Z — вернуть)", "#475569")
        self.inp_barcode.setFocus()

    # --- Live Banner & Magic Ctrl+Z Undo ---
    def _push_undo(self, action: dict) -> None:
        self._undo_stack.append(action)
        if len(self._undo_stack) > 50:
            self._undo_stack = self._undo_stack[-50:]
        self.live_banner.set_undo_enabled(bool(self._undo_stack), len(self._undo_stack))

    def _update_live_banner(self, animate: bool = False) -> None:
        if not self.current_session:
            self.live_banner.set_idle()
            self.live_banner.set_undo_enabled(False, 0)
            return
        self.live_banner.set_undo_enabled(bool(self._undo_stack), len(self._undo_stack))
        last, streak = compute_live_streak(self.scan_model.all_items())
        if not last:
            self.live_banner.set_idle()
            return
        if not last.get("is_known"):
            status = "unknown"
        elif core_engine.is_dept_mismatch(
            self.current_session.get("target_dept", ""),
            last.get("department", ""),
            True,
        ):
            status = "wrong_dept"
        else:
            status = "ok"
        self.live_banner.show_scan(last, streak, status=status, animate=animate)

    def _on_undo(self) -> None:
        if self._remote_locked:
            return
        if not self.current_session or self.stack.currentWidget() != self.page_session:
            return
        if not self._undo_stack:
            self._set_scan_status("Нет действий для отмены", "#64748B")
            return

        action = self._undo_stack.pop()
        sid = self.current_session["session_id"]
        atype = action.get("type")

        try:
            if atype == "add":
                items = action.get("items") or []
                ids = [int(it["id"]) for it in items if it.get("id") is not None]
                if ids:
                    core_engine.delete_scan_items(sid, ids)
                    self.scan_model.remove_item_ids(set(ids))
                    self.table_view.clear_excel_selection()
                    self._refresh_filter_dropdowns()
                    self._update_kpis()
                    self._update_live_banner(animate=False)
                    if len(ids) == 1:
                        bc = items[0].get("barcode", "")
                        self._set_scan_status(f"Отменён последний скан (Ctrl+Z): {bc}", "#1D4ED8")
                    else:
                        self._set_scan_status(f"Отменена вставка строк (Ctrl+Z): {len(ids)} шт.", "#1D4ED8")
            elif atype == "qty":
                item_id = int(action["item_id"])
                old_qty = float(action["old_qty"])
                saved = core_engine.update_scan_qty(sid, item_id, old_qty)
                self.scan_model.update_item_qty(item_id, saved)
                self._update_kpis()
                self._update_live_banner(animate=False)
                self._set_scan_status(f"Возвращено количество (Ctrl+Z): {fmt_qty(saved)}", "#1D4ED8")
            elif atype == "delete":
                items = action.get("items") or []
                if items:
                    core_engine.restore_scan_items(sid, items)
                    _sess, all_items = core_engine.get_session(sid)
                    self.scan_model.set_items(all_items)
                    self._refresh_filter_dropdowns()
                    self._update_kpis()
                    self._update_live_banner(animate=False)
                    self._scroll_to_bottom()
                    self._set_scan_status(f"Восстановлено строк (Ctrl+Z): {len(items)} шт.", "#1D4ED8")
        except Exception as exc:
            self.audio.play_error()
            self._set_scan_status(f"Не удалось отменить: {exc}", "#B91C1C")

        self.live_banner.set_undo_enabled(bool(self._undo_stack), len(self._undo_stack))
        self.inp_barcode.setFocus()

    # --- Filters & KPIs ---
    def _schedule_smart_sync(self) -> None:
        if self.current_session and not self._smart_sync_timer.isActive():
            self._smart_sync_timer.start(random.randint(3_000, 5_000))

    def _add_filter_dropdown_item(self, item: dict) -> None:
        loc = item.get("location") or ""
        if loc and loc not in self._seen_locs:
            self._seen_locs.add(loc)
            self.cmb_filter_loc.blockSignals(True)
            self.cmb_filter_loc.addItem(loc, loc)
            self.cmb_filter_loc.blockSignals(False)
        dept = item.get("department") or ""
        if dept and dept not in self._seen_depts:
            self._seen_depts.add(dept)
            self.cmb_filter_dept.blockSignals(True)
            self.cmb_filter_dept.addItem(dept, dept)
            self.cmb_filter_dept.blockSignals(False)

    def _refresh_filter_dropdowns(self) -> None:
        items = self.scan_model.all_items()
        locs = sorted({it.get("location") or "" for it in items if it.get("location")})
        depts = sorted({it.get("department") or "" for it in items if it.get("department")})
        self._seen_locs = set(locs)
        self._seen_depts = set(depts)

        cur_loc = self.cmb_filter_loc.currentData() or ""
        self.cmb_filter_loc.blockSignals(True)
        self.cmb_filter_loc.clear()
        self.cmb_filter_loc.addItem("Все локации", "")
        for l in locs:
            self.cmb_filter_loc.addItem(l, l)
        idx_l = self.cmb_filter_loc.findData(cur_loc)
        self.cmb_filter_loc.setCurrentIndex(idx_l if idx_l >= 0 else 0)
        self.cmb_filter_loc.blockSignals(False)

        cur_dept = self.cmb_filter_dept.currentData() or ""
        self.cmb_filter_dept.blockSignals(True)
        self.cmb_filter_dept.clear()
        self.cmb_filter_dept.addItem("Все отделы", "")
        self.cmb_filter_dept.addItem("Только неизвестные", "__UNKNOWN__")
        self.cmb_filter_dept.addItem("Другой отдел", "__OTHER__")
        for d in depts:
            self.cmb_filter_dept.addItem(d, d)
        idx_d = self.cmb_filter_dept.findData(cur_dept)
        self.cmb_filter_dept.setCurrentIndex(idx_d if idx_d >= 0 else 0)
        self.cmb_filter_dept.blockSignals(False)

    def _has_active_filters(self) -> bool:
        return bool(
            (self.cmb_filter_loc.currentData() or "")
            or (self.cmb_filter_dept.currentData() or "")
            or self.inp_search.text().strip()
            or self.kpi_unk.isChecked()
        )

    def _on_toggle_unknown_filter(self, checked: bool) -> None:
        self.cmb_filter_dept.blockSignals(True)
        if checked:
            idx = self.cmb_filter_dept.findData("__UNKNOWN__")
            if idx >= 0:
                self.cmb_filter_dept.setCurrentIndex(idx)
        else:
            if (self.cmb_filter_dept.currentData() or "") == "__UNKNOWN__":
                self.cmb_filter_dept.setCurrentIndex(0)
        self.cmb_filter_dept.blockSignals(False)
        self._apply_filters()
        self.inp_barcode.setFocus()

    def _apply_filters(self) -> None:
        dept_val = self.cmb_filter_dept.currentData() or ""
        self.kpi_unk.blockSignals(True)
        self.kpi_unk.setChecked(dept_val == "__UNKNOWN__")
        self.kpi_unk.blockSignals(False)
        self.scan_model.set_filters(
            loc=self.cmb_filter_loc.currentData() or "",
            dept=dept_val,
            query=self.inp_search.text(),
        )
        self._update_kpis()

    def _clear_filters(self, silent: bool = False) -> None:
        self.cmb_filter_loc.blockSignals(True)
        self.cmb_filter_dept.blockSignals(True)
        self.inp_search.blockSignals(True)
        self.kpi_unk.blockSignals(True)
        self.cmb_filter_loc.setCurrentIndex(0)
        self.cmb_filter_dept.setCurrentIndex(0)
        self.inp_search.clear()
        self.kpi_unk.setChecked(False)
        self.cmb_filter_loc.blockSignals(False)
        self.cmb_filter_dept.blockSignals(False)
        self.inp_search.blockSignals(False)
        self.kpi_unk.blockSignals(False)
        if not silent:
            self._apply_filters()
            self.inp_barcode.setFocus()

    def _on_qty_scanner_aborted(self, item_id: int) -> None:
        if not self.current_session:
            return
        try:
            saved = core_engine.update_scan_qty(self.current_session["session_id"], item_id, 1.0)
            self.scan_model.update_item_qty(item_id, saved)
        except Exception:
            pass
        self.audio.play_error()
        self.table_view.clear_excel_selection()
        self._update_kpis()
        self._update_live_banner(animate=False)
        self._set_scan_status("Скан или число > 9999 в Кол-во — отменено, сброшено на 1", "#B91C1C")
        self.inp_barcode.setFocus()

    def _toggle_dark_mode(self) -> None:
        self._dark_mode = not self._dark_mode
        prefs = core_engine.load_ui_prefs()
        prefs["dark_mode"] = self._dark_mode
        core_engine.save_ui_prefs(prefs)
        self._apply_theme(self._dark_mode)

    def _apply_theme(self, dark: bool) -> None:
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(DARK_QSS if dark else APP_QSS)
        self.btn_theme.setText("☀️" if dark else "🌙")
        self.scan_model.set_dark_mode(dark)
        self.live_banner.set_dark_mode(dark)
        self._update_live_banner(animate=False)

    def activate_from_second_instance(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.showMaximized()
        self.raise_()
        self.activateWindow()
        if self.current_session and self.stack.currentWidget() == self.page_session:
            self._unlock_and_focus_barcode()

    def _apply_kpi_labels(self) -> None:
        self.kpi_qty.setText(f"Шт: {fmt_qty(self._kpi_total_qty)}")
        self.kpi_rows.setText(f"Строк: {self._kpi_rows}")
        self.kpi_unk.setText(f"Неизв: {self._kpi_unk}")
        want_warn = self._kpi_unk > 0
        if want_warn != self._kpi_unk_warn:
            self._kpi_unk_warn = want_warn
            self.kpi_unk.setObjectName("KpiChipWarn" if want_warn else "KpiChip")
            self.kpi_unk.style().unpolish(self.kpi_unk)
            self.kpi_unk.style().polish(self.kpi_unk)
        self.kpi_lsp.setText(f"LSP: {fmt_money(self._kpi_total_lsp)}")

    def _update_kpis_incremental(self, item: dict) -> None:
        q = float(item.get("quantity") or 0.0)
        lsp = float(item.get("lsp") or 0.0)
        self._kpi_total_qty += q
        self._kpi_rows += 1
        if not item.get("is_known"):
            self._kpi_unk += 1
        self._kpi_total_lsp += q * lsp
        self._apply_kpi_labels()

    def _update_kpis(self) -> None:
        items = self.scan_model.all_items()
        self._kpi_total_qty = sum(float(it.get("quantity") or 0) for it in items)
        self._kpi_rows = len(items)
        self._kpi_unk = sum(1 for it in items if not it.get("is_known"))
        self._kpi_total_lsp = sum(float(it.get("quantity") or 0) * float(it.get("lsp") or 0) for it in items)
        self._apply_kpi_labels()

    # --- Save & Send to Bot ---
    def _on_finish_session(self) -> None:
        if self._remote_locked:
            self._show_alert('🔒 Сеанс заблокирован старшим аудитором.', 'danger')
            return
        if not self.current_session:
            return
        sid = self.current_session["session_id"]
        self.btn_finish.setEnabled(False)
        self.btn_finish.setText("Отправка...")

        def _ok(res: dict) -> None:
            self.btn_finish.setEnabled(True)
            self.btn_finish.setText("Закончить пересчёт")
            lvl = "success" if res.get("uploaded") else "warning"
            self._show_alert(res.get("message", "Сохранено."), lvl, auto_hide_ms=9000)
            self.inp_barcode.setFocus()

        def _err(err: str) -> None:
            self.btn_finish.setEnabled(True)
            self.btn_finish.setText("Закончить пересчёт")
            self._show_alert(f"Ошибка отправки: {err}", "danger")

        self._start_worker(core_engine.finish_session, _ok, _err, sid)

    def _show_about_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("О программе — InverScan")
        dlg.setFixedSize(420, 235)
        dlg.setStyleSheet(
            "QDialog { background-color: #FFFFFF; }"
            "QLabel { color: #0F172A; font-family: 'Segoe UI', Arial, sans-serif; }"
        )
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)

        # Header row: IS badge + Title + Version
        top = QHBoxLayout()
        top.setSpacing(12)
        badge = QLabel("IS")
        badge.setFixedSize(44, 44)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            "background-color: #107C41; color: #FFFFFF; font-size: 16pt; "
            "font-weight: 700; border-radius: 10px;"
        )
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        lbl_t = QLabel(f"InverScan  v{APP_VERSION}")
        lbl_t.setStyleSheet("font-size: 13pt; font-weight: 700; color: #0F172A;")
        lbl_sub = QLabel("Система инвентаризации и учёта товаров")
        lbl_sub.setStyleSheet("font-size: 9pt; color: #64748B;")
        title_col.addWidget(lbl_t)
        title_col.addWidget(lbl_sub)
        top.addWidget(badge)
        top.addLayout(title_col, 1)
        lay.addLayout(top)

        # Info Card
        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; }"
        )
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(14, 12, 14, 12)
        c_lay.setSpacing(6)

        lbl_tech = QLabel("Native Desktop (Qt6 / SQLite WAL)  •  Cloud Sync")
        lbl_tech.setStyleSheet("font-size: 8.5pt; color: #334155; border: none;")

        lbl_author = QLabel("Автор: Джураев Сардор  •  © 2026")
        lbl_author.setStyleSheet("font-size: 8pt; color: #64748B; border: none;")

        c_lay.addWidget(lbl_tech)
        c_lay.addWidget(lbl_author)
        lay.addWidget(card)

        lay.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_ok = QPushButton("Закрыть")
        btn_ok.setObjectName("PrimaryBlue")
        btn_ok.setFixedWidth(100)
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.clicked.connect(dlg.accept)
        btn_row.addWidget(btn_ok)
        lay.addLayout(btn_row)

        dlg.exec()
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


SINGLE_INSTANCE_KEY = "InverScan_SingleInstance_v2"


def main() -> None:
    # Корректное масштабирование на HiDPI экранах Windows 10/11
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("InverScan")
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")

    # Защита от повторного запуска (Single Instance)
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

    win = InverScanWindow()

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
