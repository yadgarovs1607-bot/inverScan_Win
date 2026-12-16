"""Виртуализированная модель таблицы сканирования (15 000+ строк @ 60 FPS)."""

from collections import Counter
from typing import Any, Dict, List, Optional, Set

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import QWidget

import core_engine
from excel_filter import natural_sort_key
from scanner_ui.constants import (
    COL_ART,
    COL_BC,
    COL_DEPT,
    COL_LOC,
    COL_LSP,
    COL_NAME,
    COL_NUM,
    COL_QTY,
    COL_STATUS,
    COL_TYPE,
    SPACER_ROWS,
    fmt_money,
    fmt_qty,
)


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
        self._col_filters: Dict[int, Set[str]] = {}
        self._sort_col: Optional[int] = None
        self._sort_asc: bool = True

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
            self._bg_white = QBrush(QColor("#1E1E1E"))
            self._bg_zebra = QBrush(QColor("#232325"))
            self._bg_unknown = QBrush(QColor("#3F1D1D"))
            self._bg_mismatch = QBrush(QColor("#3D2C0A"))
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

    def cell_filter_value(self, it: dict, col: int) -> str:
        if col == COL_LOC:
            v = str(it.get("location") or "").strip()
        elif col == COL_ART:
            v = str(it.get("article") or "").strip()
        elif col == COL_BC:
            v = str(it.get("barcode") or "").strip()
        elif col == COL_QTY:
            v = fmt_qty(it.get("quantity", 1))
        elif col == COL_NAME:
            v = str(it.get("product_name") or "").strip()
        elif col == COL_DEPT:
            v = str(it.get("department") or "").strip()
        elif col == COL_TYPE:
            v = str(it.get("product_type") or "").strip()
        elif col == COL_LSP:
            v = fmt_money(it.get("lsp", 0))
        elif col == COL_STATUS:
            is_known = bool(it.get("is_known"))
            if not is_known:
                v = "Не найден"
            elif core_engine.is_dept_mismatch(self._target_dept, it.get("department", ""), is_known):
                v = "Другой отдел"
            else:
                v = "OK"
        else:
            v = ""
        return v if v else "(Пустые)"

    def _sort_key_for_item(self, it: dict, col: int):
        if col == COL_QTY:
            return float(it.get("quantity") or 0.0)
        if col == COL_LSP:
            return float(it.get("lsp") or 0.0)
        return natural_sort_key(self.cell_filter_value(it, col))

    def _matches_filter(self, it: dict, ignore_col: Optional[int] = None) -> bool:
        if not self._col_filters:
            return True
        for c, allowed in self._col_filters.items():
            if ignore_col is not None and c == ignore_col:
                continue
            if self.cell_filter_value(it, c) not in allowed:
                return False
        return True

    def has_active_filters(self) -> bool:
        return bool(self._col_filters)

    def active_filter_cols(self) -> Set[int]:
        return set(self._col_filters.keys())

    def active_allowed_for_col(self, col: int) -> Optional[Set[str]]:
        return self._col_filters.get(col)

    def sort_state(self) -> tuple[Optional[int], bool]:
        return self._sort_col, self._sort_asc

    def unique_values_for_column(self, col: int) -> List[tuple[str, int]]:
        counts: Counter = Counter()
        for it in self._all_items:
            if self._matches_filter(it, ignore_col=col):
                counts[self.cell_filter_value(it, col)] += 1
        vals = list(counts.items())
        if col in (COL_QTY, COL_LSP):
            def _num_key(pair):
                raw = pair[0].replace(" ", "").replace(",", ".")
                try:
                    return (0, float(raw))
                except ValueError:
                    return (1, 0.0)
            vals.sort(key=_num_key)
        else:
            vals.sort(key=lambda pair: natural_sort_key(pair[0]))
        return vals

    def set_column_filter(self, col: int, allowed: Optional[Set[str]]) -> None:
        if allowed is None:
            self._col_filters.pop(col, None)
        else:
            self._col_filters[col] = set(allowed)
        self._rebuild_visible()

    def clear_all_filters(self) -> None:
        self._col_filters.clear()
        self._sort_col = None
        self._sort_asc = True
        self._rebuild_visible()

    def sort_by_column(self, col: int, ascending: bool) -> None:
        self._sort_col = col
        self._sort_asc = bool(ascending)
        self._rebuild_visible()

    def _rebuild_visible(self) -> None:
        self.beginResetModel()
        if not self._col_filters:
            rows = list(self._all_items)
        else:
            rows = [it for it in self._all_items if self._matches_filter(it)]
        if self._sort_col is not None:
            sc = self._sort_col
            rows.sort(key=lambda it: self._sort_key_for_item(it, sc), reverse=not self._sort_asc)
        self._rows = rows
        self.endResetModel()

    def update_items_qty_bulk(self, updates: Dict[int, float]) -> int:
        if not updates:
            return 0
        for it in self._all_items:
            iid = it["id"]
            if iid in updates:
                it["quantity"] = updates[iid]
        min_r = None
        max_r = None
        touched = 0
        for idx, it in enumerate(self._rows):
            iid = it["id"]
            if iid in updates:
                it["quantity"] = updates[iid]
                if min_r is None:
                    min_r = idx
                max_r = idx
                touched += 1
        if min_r is not None and max_r is not None:
            self.dataChanged.emit(
                self.index(min_r, COL_QTY),
                self.index(max_r, COL_QTY),
                [Qt.ItemDataRole.DisplayRole],
            )
        return touched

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
