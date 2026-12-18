"""Действия сканирования: штрихкод, артикул, массовая вставка, Кол-во, удаление, Undo Ctrl+Z, KPI и отправка."""

import time
from typing import Dict, List

from PySide6.QtWidgets import QMessageBox

import core_engine
from scanner_ui.constants import (
    COL_QTY,
    fmt_money,
    fmt_qty,
    parse_clipboard_pairs,
)
from scanner_ui.live_banner import compute_live_streak


class ScanActionsMixin:
    def _on_scan_barcode(self) -> None:
        if not self.current_session:
            return
        raw = self.inp_barcode.text().strip()
        self.inp_barcode.clear()
        if not raw:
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

        # Excel-style Кол-во multi-cell fill: if selected cells are exclusively in COL_QTY
        # and clipboard contains 1 (or N) numeric qty values, fill all selected Кол-во cells!
        sel_cells = self.table_view.selected_excel_cells()
        if not sel_cells and self.table_view.hasFocus():
            cur = self.table_view.currentIndex()
            if cur.isValid() and cur.row() < self.scan_model.real_row_count() and cur.column() == COL_QTY:
                sel_cells = [(cur.row(), COL_QTY)]

        if sel_cells and all(c == COL_QTY for _, c in sel_cells):
            raw_lines = [ln.strip() for ln in (clip_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip()]
            parsed_qtys: List[float] = []
            valid_qty_clip = bool(raw_lines)
            for ln in raw_lines:
                if "\t" in ln:
                    valid_qty_clip = False
                    break
                token = ln.replace(" ", "").replace(",", ".")
                try:
                    val = float(token)
                except ValueError:
                    valid_qty_clip = False
                    break
                if val <= 0 or val > 9999:
                    valid_qty_clip = False
                    break
                parsed_qtys.append(val)

            if valid_qty_clip and parsed_qtys:
                rows_sorted = sorted({r for r, _ in sel_cells})
                db_updates: List[tuple[int, float]] = []
                model_updates: Dict[int, float] = {}
                undo_prev: List[tuple[int, float]] = []
                for idx_i, r in enumerate(rows_sorted):
                    it = self.scan_model.item_at(r)
                    if not it:
                        continue
                    target_q = parsed_qtys[0] if len(parsed_qtys) == 1 else parsed_qtys[idx_i % len(parsed_qtys)]
                    iid = int(it["id"])
                    old_q = float(it.get("quantity") or 1.0)
                    if abs(old_q - target_q) > 1e-9:
                        undo_prev.append((iid, old_q))
                    db_updates.append((iid, target_q))
                    model_updates[iid] = target_q

                if db_updates:
                    try:
                        core_engine.update_scan_qty_bulk(self.current_session["session_id"], db_updates)
                    except Exception as exc:
                        self.audio.play_error()
                        self._show_alert(str(exc), "danger")
                        return
                    self.scan_model.update_items_qty_bulk(model_updates)
                    if undo_prev:
                        self._push_undo({"type": "qty_bulk", "prev": undo_prev})
                        self._schedule_smart_sync()
                    self._update_kpis()
                    self._update_live_banner(animate=False)
                    if len(parsed_qtys) == 1:
                        self._set_scan_status(
                            f"Заполнено Кол-во ({len(db_updates)} ячеек) → {fmt_qty(parsed_qtys[0])}",
                            "#15803D",
                        )
                    else:
                        self._set_scan_status(f"Обновлено Кол-во в ячейках: {len(db_updates)}", "#15803D")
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
            self.btn_bulk_del.setText(f" Удалить ({len(ids)})")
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
        ids = self.table_view.selected_row_ids()
        if ids:
            self._on_delete_item_ids(ids)

    def _on_delete_item_ids(self, ids: List[int]) -> None:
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
            elif atype == "qty_bulk":
                prev_list = action.get("prev") or []
                if prev_list:
                    core_engine.update_scan_qty_bulk(sid, prev_list)
                    self.scan_model.update_items_qty_bulk({int(iid): float(q) for iid, q in prev_list})
                    self._schedule_smart_sync()
                    self._update_kpis()
                    self._update_live_banner(animate=False)
                    self._set_scan_status(f"Отменена массовая вставка Кол-во (Ctrl+Z): {len(prev_list)} ячеек", "#1D4ED8")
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
        if not self.current_session:
            return
        sid = self.current_session["session_id"]
        self.btn_finish.setEnabled(False)
        self.btn_finish.setText("" if self._sidebar_collapsed else "  Отправка...")

        def _ok(res: dict) -> None:
            self.btn_finish.setEnabled(True)
            self.btn_finish.setText("" if self._sidebar_collapsed else "  Закончить пересчёт")
            lvl = "success" if res.get("uploaded") else "warning"
            self._show_alert(res.get("message", "Сохранено."), lvl, auto_hide_ms=9000)
            self.inp_barcode.setFocus()

        def _err(err: str) -> None:
            self.btn_finish.setEnabled(True)
            self.btn_finish.setText("" if self._sidebar_collapsed else "  Закончить пересчёт")
            self._show_alert(f"Ошибка отправки: {err}", "danger")

        self._start_worker(core_engine.finish_session, _ok, _err, sid)
