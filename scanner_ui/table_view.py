"""Excel-таблица (стрелки, Shift, Ctrl+C/V, мгновенный ввод Кол-во) и умное поле штрихкода."""

import re
from typing import Any, Dict, List, Optional, Set, Tuple

from PySide6.QtCore import (
    QEvent,
    QItemSelection,
    QItemSelectionModel,
    QModelIndex,
    QRect,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHeaderView,
    QLineEdit,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QWidget,
)

import core_engine
from excel_filter import ExcelFilterHeaderView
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
    EXCEL_COLS,
    fmt_qty,
)
from scanner_ui.table_model import ScanTableModel


class ExcelCellDelegate(QStyledItemDelegate):
    def __init__(self, table_view: "ExcelScanTableView") -> None:
        super().__init__(table_view)
        self._view = table_view
        self._sel_fill = QColor(2, 132, 199, 36)  # Мягкий Excel-зелёный фон выделения
        self._active_pen = QPen(QColor("#0284C7"), 2)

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

        self.filter_header = ExcelFilterHeaderView(self, skip_cols={COL_NUM})
        self.setHorizontalHeader(self.filter_header)
        hh = self.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setStretchLastSection(False)
        widths = {
            COL_NUM: (46, QHeaderView.ResizeMode.Fixed),
            COL_LOC: (92, QHeaderView.ResizeMode.Fixed),
            COL_ART: (122, QHeaderView.ResizeMode.Interactive),
            COL_BC: (158, QHeaderView.ResizeMode.Interactive),
            COL_QTY: (86, QHeaderView.ResizeMode.Fixed),
            COL_NAME: (240, QHeaderView.ResizeMode.Stretch),
            COL_DEPT: (124, QHeaderView.ResizeMode.Interactive),
            COL_TYPE: (120, QHeaderView.ResizeMode.Interactive),
            COL_LSP: (92, QHeaderView.ResizeMode.Fixed),
            COL_STATUS: (96, QHeaderView.ResizeMode.Fixed),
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
            "QLineEdit { background: #FFFFFF; color: #0F172A; border: 2px solid #0284C7; "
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
