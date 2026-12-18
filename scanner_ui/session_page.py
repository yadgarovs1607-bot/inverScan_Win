"""Рабочий экран сеанса: боковая панель, Excel-фильтры, навигация локаций и фоновая синхронизация."""

import random
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QRect, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import core_engine
from excel_filter import ExcelColumnFilterPopup
from scanner_ui.constants import (
    APP_VERSION,
    COL_BC,
    COL_LSP,
    COL_NAME,
    COL_QTY,
    COL_STATUS,
    fmt_qty,
)
from scanner_ui.live_banner import LiveScanBanner
from scanner_ui.table_model import ScanTableModel
from scanner_ui.table_view import BarcodeLineEdit, ExcelScanTableView
from ui_icons import make_brand_pixmap, make_icon


class SessionPageMixin:
    def _build_session_page(self) -> QWidget:
        page = QWidget()
        shell = QHBoxLayout(page)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # ---- LEFT COLLAPSIBLE SIDEBAR (Classic Win32 Enterprise) ----
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(228)
        self._sb_lay = QVBoxLayout(self.sidebar)
        sb = self._sb_lay
        sb.setContentsMargins(8, 8, 8, 8)
        sb.setSpacing(6)

        # Brand + Collapse (switches cleanly to vertical centered when collapsed)
        self._sb_hdr_row = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        hdr_row = self._sb_hdr_row
        hdr_row.setContentsMargins(2, 0, 0, 4)
        hdr_row.setSpacing(7)
        self.sb_logo = QLabel()
        sb_logo = self.sb_logo
        sb_logo.setObjectName("LogoBadge")
        sb_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sb_logo.setFixedSize(28, 28)
        sb_logo.setPixmap(make_brand_pixmap("child", 28))
        self.sb_brand_box = QWidget()
        bb_lay = QVBoxLayout(self.sb_brand_box)
        bb_lay.setContentsMargins(0, 0, 0, 0)
        bb_lay.setSpacing(0)
        lbl_bt = QLabel("REVIS")
        lbl_bt.setObjectName("BrandTitle")
        lbl_bs = QLabel(f"Терминал • v{APP_VERSION}")
        lbl_bs.setObjectName("BrandSub")
        bb_lay.addWidget(lbl_bt)
        bb_lay.addWidget(lbl_bs)

        self.btn_collapse = QPushButton()
        self.btn_collapse.setObjectName("IconBtn")
        self.btn_collapse.setFixedSize(28, 28)
        self.btn_collapse.setIconSize(QSize(17, 17))
        self.btn_collapse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_collapse.setToolTip("Свернуть / развернуть панель")
        self.btn_collapse.clicked.connect(self._toggle_sidebar)

        hdr_row.addWidget(sb_logo)
        hdr_row.addWidget(self.sb_brand_box, 1)
        hdr_row.addWidget(self.btn_collapse)
        sb.addLayout(hdr_row)

        # Active Session Card + Home button
        self.sb_session_card = QFrame()
        self.sb_session_card.setObjectName("SidebarCard")
        sc_lay = QVBoxLayout(self.sb_session_card)
        sc_lay.setContentsMargins(10, 9, 10, 9)
        sc_lay.setSpacing(6)

        self.lbl_session_branch = QLabel("Филиал")
        self.lbl_session_branch.setStyleSheet("font-size: 8.5pt; font-weight: 700;")
        self.lbl_session_branch.setWordWrap(True)
        self.lbl_session_pill = QLabel("")
        self.lbl_session_pill.setObjectName("SidebarMuted")
        self.lbl_session_pill.setWordWrap(True)

        self.btn_home = QPushButton("  На главную")
        self.btn_home.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home.clicked.connect(self._go_home)

        sc_lay.addWidget(self.lbl_session_branch)
        sc_lay.addWidget(self.lbl_session_pill)
        sc_lay.addWidget(self.btn_home)
        sb.addWidget(self.sb_session_card)

        # Compact Home icon button (visible only when sidebar is collapsed)
        self.btn_home_mini = QPushButton()
        self.btn_home_mini.setObjectName("NavPill")
        self.btn_home_mini.setProperty("collapsed", "true")
        self.btn_home_mini.setIconSize(QSize(18, 18))
        self.btn_home_mini.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home_mini.setToolTip("На главную")
        self.btn_home_mini.setVisible(False)
        self.btn_home_mini.clicked.connect(self._go_home)
        sb.addWidget(self.btn_home_mini)

        # Location Navigator Block
        self.lbl_sec_loc = QLabel("ТЕКУЩАЯ ЛОКАЦИЯ")
        self.lbl_sec_loc.setObjectName("NavSection")
        sb.addWidget(self.lbl_sec_loc)

        self.loc_card = QFrame()
        loc_card = self.loc_card
        loc_card.setObjectName("LocCard")
        self._lc_lay = QVBoxLayout(loc_card)
        lc_lay = self._lc_lay
        lc_lay.setContentsMargins(8, 10, 8, 10)
        lc_lay.setSpacing(2)
        self.lbl_loc_sub = QLabel("Стеллаж / Зона")
        self.lbl_loc_sub.setObjectName("LocSub")
        self.lbl_loc_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_loc_badge = QLabel("A-1")
        self.lbl_loc_badge.setObjectName("LocBadge")
        self.lbl_loc_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lc_lay.addWidget(self.lbl_loc_sub)
        lc_lay.addWidget(self.lbl_loc_badge)
        sb.addWidget(loc_card)

        self.loc_nav_row_w = QWidget()
        ln_lay = QHBoxLayout(self.loc_nav_row_w)
        ln_lay.setContentsMargins(0, 0, 0, 0)
        ln_lay.setSpacing(6)
        self.btn_prev_loc = QPushButton("Пред.")
        self.btn_prev_loc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev_loc.clicked.connect(lambda: self._change_loc("prev"))

        self.btn_next_loc = QPushButton("A-2")
        self.btn_next_loc.setObjectName("PrimaryBlue")
        self.btn_next_loc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next_loc.clicked.connect(lambda: self._change_loc("next"))

        ln_lay.addWidget(self.btn_prev_loc, 1)
        ln_lay.addWidget(self.btn_next_loc, 1)
        sb.addWidget(self.loc_nav_row_w)

        self.btn_toggle_zone = QPushButton("  Перейти на склад")
        self.btn_toggle_zone.setObjectName("NavPill")
        self.btn_toggle_zone.setIconSize(QSize(18, 18))
        self.btn_toggle_zone.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_zone.clicked.connect(self._on_toggle_zone)
        sb.addWidget(self.btn_toggle_zone)

        # Catalog Section (Google Drive Storage widget style)
        div1 = QFrame()
        div1.setObjectName("SidebarDivider")
        sb.addSpacing(2)
        sb.addWidget(div1)

        self.lbl_sec_base = QLabel("БАЗА ТОВАРОВ")
        self.lbl_sec_base.setObjectName("NavSection")
        sb.addWidget(self.lbl_sec_base)

        self.btn_load_data = QPushButton("  Загрузить Data")
        self.btn_load_data.setObjectName("NavPill")
        self.btn_load_data.setIconSize(QSize(18, 18))
        self.btn_load_data.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_load_data.clicked.connect(self._on_import_catalog)
        sb.addWidget(self.btn_load_data)

        self.lbl_sb_catalog = QLabel("База: 0 поз.")
        self.lbl_sb_catalog.setObjectName("SidebarMuted")
        self.lbl_sb_catalog.setContentsMargins(10, 0, 0, 0)
        self.lbl_sb_catalog.setWordWrap(True)
        sb.addWidget(self.lbl_sb_catalog)

        sb.addStretch(1)

        # Isolated Bottom Primary Finish CTA + Theme + About
        div2 = QFrame()
        div2.setObjectName("SidebarDivider")
        sb.addWidget(div2)

        self.btn_finish = QPushButton("  Закончить пересчёт")
        self.btn_finish.setObjectName("ExcelGreen")
        self.btn_finish.setIconSize(QSize(18, 18))
        self.btn_finish.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_finish.clicked.connect(self._on_finish_session)
        sb.addWidget(self.btn_finish)

        self._sb_foot_row = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        foot = self._sb_foot_row
        foot.setContentsMargins(4, 2, 2, 0)
        foot.setSpacing(6)
        self.lbl_sync_hint = QLabel("Синхр. 3–5с")
        self.lbl_sync_hint.setObjectName("SidebarMuted")

        self.btn_theme = QPushButton()
        self.btn_theme.setObjectName("IconBtn")
        self.btn_theme.setFixedSize(28, 28)
        self.btn_theme.setIconSize(QSize(17, 17))
        self.btn_theme.setToolTip("Тёмная / светлая тема")
        self.btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_theme.clicked.connect(self._toggle_dark_mode)

        self.btn_about = QPushButton()
        self.btn_about.setObjectName("IconBtn")
        self.btn_about.setFixedSize(28, 28)
        self.btn_about.setIconSize(QSize(17, 17))
        self.btn_about.setToolTip("О программе")
        self.btn_about.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_about.clicked.connect(self._show_about_dialog)

        foot.addWidget(self.lbl_sync_hint, 1)
        foot.addWidget(self.btn_theme)
        foot.addWidget(self.btn_about)
        sb.addLayout(foot)

        shell.addWidget(self.sidebar)

        # ---- RIGHT WORKSPACE (Minimal adaptivity: fixed min width inside QScrollArea) ----
        ws_scroll = QScrollArea()
        ws_scroll.setWidgetResizable(True)
        ws_scroll.setFrameShape(QFrame.Shape.NoFrame)

        ws = QWidget()
        ws.setMinimumWidth(900)
        lay = QVBoxLayout(ws)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Broadcast messages from REVIS Control display as bottom-right toast cards

        # 1. Compact Classic Win32 Scan Command Bar (Ordered Barcode + Article + KPIs)
        ribbon = QFrame()
        ribbon.setObjectName("RibbonBar")
        ribbon.setFixedHeight(44)
        r_lay = QHBoxLayout(ribbon)
        r_lay.setContentsMargins(10, 6, 10, 6)
        r_lay.setSpacing(6)

        self.inp_barcode = BarcodeLineEdit()
        self.inp_barcode.setObjectName("BarcodeInput")
        self.inp_barcode.setPlaceholderText("Штрихкод")
        self.inp_barcode.setFixedWidth(215)
        self.inp_barcode.setFixedHeight(28)
        self.inp_barcode.returnPressed.connect(self._on_scan_barcode)
        self.inp_barcode.jump_to_last_qty.connect(self._jump_to_last_qty)
        self.inp_barcode.jump_to_table.connect(self._jump_to_table_bottom)
        self.inp_barcode.paste_bulk.connect(self._on_bulk_paste)
        self.inp_barcode.escape_pressed.connect(self._unlock_and_focus_barcode)
        self.inp_barcode.clicked_unlock.connect(self.table_view_clear_if_locked)
        self.inp_barcode.undo_requested.connect(self._on_undo)

        self.inp_article = QLineEdit()
        self.inp_article.setPlaceholderText("Артикул")
        self.inp_article.setFixedWidth(130)
        self.inp_article.setFixedHeight(28)
        self.inp_article.returnPressed.connect(self._on_scan_article)

        self.kpi_qty = QLabel("Шт: 0")
        self.kpi_qty.setObjectName("KpiChip")
        self.kpi_qty.setFixedHeight(26)
        self.kpi_rows = QLabel("Строк: 0")
        self.kpi_rows.setObjectName("KpiChip")
        self.kpi_rows.setFixedHeight(26)
        self.kpi_unk = QPushButton("Неизв: 0")
        self.kpi_unk.setObjectName("KpiChip")
        self.kpi_unk.setFixedHeight(26)
        self.kpi_unk.setCheckable(True)
        self.kpi_unk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.kpi_unk.setToolTip("Показать только неизвестные товары (фильтр столбца Статус)")
        self.kpi_unk.clicked.connect(self._on_toggle_unknown_filter)
        self.kpi_lsp = QLabel("LSP: 0")
        self.kpi_lsp.setObjectName("KpiChip")
        self.kpi_lsp.setFixedHeight(26)

        r_lay.addWidget(self.inp_barcode)
        r_lay.addWidget(self.inp_article)
        r_lay.addStretch(1)
        r_lay.addWidget(self.kpi_qty)
        r_lay.addWidget(self.kpi_rows)
        r_lay.addWidget(self.kpi_unk)
        self.btn_session_refresh = QPushButton()
        self.btn_session_refresh.setObjectName("SubtleRefreshBtn")
        self.btn_session_refresh.setFixedSize(26, 26)
        self.btn_session_refresh.setIconSize(QSize(15, 15))
        self.btn_session_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_session_refresh.setToolTip("Обновить и синхронизировать")
        self.btn_session_refresh.clicked.connect(self._on_manual_refresh)

        r_lay.addWidget(self.kpi_lsp)
        r_lay.addWidget(self.btn_session_refresh)
        self._ribbon_bar = ribbon
        self._ribbon_bar.installEventFilter(self)
        lay.addWidget(ribbon)

        # 2. Slim Status Strip (Status + Filter Reset + Bulk Delete)
        sub = QFrame()
        sub.setObjectName("SubBar")
        sub.setFixedHeight(30)
        s_lay = QHBoxLayout(sub)
        s_lay.setContentsMargins(10, 3, 10, 3)
        s_lay.setSpacing(6)

        self.lbl_scan_status = QLabel("Готов к сканированию")
        self.lbl_scan_status.setStyleSheet("color: #555555; font-size: 8.5pt; font-weight: 600;")

        self.btn_reset_col_filters = QPushButton(" Сбросить фильтры")
        self.btn_reset_col_filters.setFixedHeight(22)
        self.btn_reset_col_filters.setVisible(False)
        self.btn_reset_col_filters.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_col_filters.clicked.connect(self._clear_filters)

        self.btn_bulk_del = QPushButton(" Удалить (0)")
        self.btn_bulk_del.setObjectName("DangerBtn")
        self.btn_bulk_del.setFixedHeight(22)
        self.btn_bulk_del.setVisible(False)
        self.btn_bulk_del.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_bulk_del.clicked.connect(self._on_bulk_delete_btn)

        s_lay.addWidget(self.lbl_scan_status, 1)
        s_lay.addWidget(self.btn_reset_col_filters)
        s_lay.addWidget(self.btn_bulk_del)
        self._sub_bar = sub
        self._sub_bar.installEventFilter(self)
        lay.addWidget(sub)

        # 2.5 Live Last-Scan Banner
        self.live_banner = LiveScanBanner(self)
        self.live_banner.undo_clicked.connect(self._on_undo)
        lay.addWidget(self.live_banner)

        # 3. Main Virtualized Excel Grid with Excel Header Column Filters
        self.scan_model = ScanTableModel(self)
        self.table_view = ExcelScanTableView(self.scan_model, self)
        self.table_view.qty_committed.connect(self._on_qty_committed)
        self.table_view.qty_scanner_aborted.connect(self._on_qty_scanner_aborted)
        self.table_view.paste_requested.connect(self._on_bulk_paste)
        self.table_view.delete_requested.connect(self._on_delete_item_ids)
        self.table_view.selection_state_changed.connect(self._on_table_selection_changed)
        self.table_view.status_hint.connect(lambda msg: self._set_scan_status(msg, "#005A9E"))
        self.table_view.return_to_barcode.connect(self._unlock_and_focus_barcode)
        self.table_view.forward_char_to_barcode.connect(self._on_forward_char_to_barcode)
        self.table_view.undo_requested.connect(self._on_undo)
        self.table_view.filter_header.filter_clicked.connect(self._open_column_filter_popup)
        lay.addWidget(self.table_view, 1)

        ws_scroll.setWidget(ws)
        shell.addWidget(ws_scroll, 1)
        return page

    def _sync_loc_badge_text(self) -> None:
        shelf = str((self.current_session or {}).get("shelf") or "A-1")
        if self._sidebar_collapsed:
            short = "СКЛ" if shelf.upper().startswith("СКЛ") or shelf.upper() == "SKLAD" else shelf
            self.lbl_loc_badge.setText(short)
            self.loc_card.setToolTip(f"Текущая локация: {shelf}")
        else:
            self.lbl_loc_badge.setText(shelf)
            self.loc_card.setToolTip("")

    def _toggle_sidebar(self) -> None:
        self._sidebar_collapsed = not self._sidebar_collapsed
        c = self._sidebar_collapsed
        self.sidebar.setFixedWidth(58 if c else 228)
        self._sb_lay.setContentsMargins(7, 8, 7, 8) if c else self._sb_lay.setContentsMargins(8, 8, 8, 8)
        self.sb_brand_box.setVisible(not c)
        self.sb_session_card.setVisible(not c)
        self.btn_home_mini.setVisible(c)
        self.lbl_sec_loc.setVisible(not c)
        self.lbl_loc_sub.setVisible(not c)
        self.loc_nav_row_w.setVisible(not c)
        self.lbl_sec_base.setVisible(not c)
        self.lbl_sb_catalog.setVisible(not c)
        self.lbl_sync_hint.setVisible(not c)

        # Compact location badge when collapsed — zero text clipping!
        self._lc_lay.setContentsMargins(2, 6, 2, 6) if c else self._lc_lay.setContentsMargins(8, 10, 8, 10)
        self.lbl_loc_badge.setProperty("compact", "true" if c else "false")
        self.lbl_loc_badge.style().unpolish(self.lbl_loc_badge)
        self.lbl_loc_badge.style().polish(self.lbl_loc_badge)
        self._sync_loc_badge_text()

        # Stack header & footer vertically and centered when collapsed — zero collision
        if c:
            self._sb_hdr_row.setDirection(QBoxLayout.Direction.TopToBottom)
            self._sb_hdr_row.setContentsMargins(0, 0, 0, 4)
            self._sb_hdr_row.setSpacing(6)
            self._sb_hdr_row.setAlignment(self.sb_logo, Qt.AlignmentFlag.AlignHCenter)
            self._sb_hdr_row.setAlignment(self.btn_collapse, Qt.AlignmentFlag.AlignHCenter)
            self._sb_foot_row.setDirection(QBoxLayout.Direction.TopToBottom)
            self._sb_foot_row.setContentsMargins(0, 4, 0, 0)
            self._sb_foot_row.setSpacing(4)
            self._sb_foot_row.setAlignment(self.btn_theme, Qt.AlignmentFlag.AlignHCenter)
            self._sb_foot_row.setAlignment(self.btn_about, Qt.AlignmentFlag.AlignHCenter)
        else:
            self._sb_hdr_row.setDirection(QBoxLayout.Direction.LeftToRight)
            self._sb_hdr_row.setContentsMargins(2, 0, 0, 4)
            self._sb_hdr_row.setSpacing(7)
            self._sb_hdr_row.setAlignment(self.sb_logo, Qt.AlignmentFlag.AlignVCenter)
            self._sb_hdr_row.setAlignment(self.btn_collapse, Qt.AlignmentFlag.AlignVCenter)
            self._sb_foot_row.setDirection(QBoxLayout.Direction.LeftToRight)
            self._sb_foot_row.setContentsMargins(4, 2, 2, 0)
            self._sb_foot_row.setSpacing(6)
            self._sb_foot_row.setAlignment(self.btn_theme, Qt.AlignmentFlag.AlignVCenter)
            self._sb_foot_row.setAlignment(self.btn_about, Qt.AlignmentFlag.AlignVCenter)

        for b in (self.btn_toggle_zone, self.btn_load_data, self.btn_finish):
            b.setProperty("collapsed", "true" if c else "false")
            b.style().unpolish(b)
            b.style().polish(b)

        if c:
            self.btn_toggle_zone.setText("")
            self.btn_load_data.setText("")
            self.btn_finish.setText("")
        else:
            zone = ((self.current_session or {}).get("zone") or "ZAL").upper()
            self.btn_toggle_zone.setText("  Вернуться в зал" if zone == "SKLAD" else "  Перейти на склад")
            self.btn_load_data.setText("  Загрузить Data")
            self.btn_finish.setText("  Закончить пересчёт")
        self._refresh_sidebar_icons()

    def _refresh_sidebar_icons(self) -> None:
        dark = getattr(self, "_dark_mode", False)
        muted = "#94A3B8" if dark else "#475569"
        cyan = "#38BDF8" if dark else "#0284C7"
        subtle_ref = "#525D73" if dark else "#94A3B8"

        zone = ((self.current_session or {}).get("zone") or "ZAL").upper()
        zone_icon = "store" if zone == "SKLAD" else "warehouse"

        self.btn_collapse.setIcon(make_icon("panel_right" if self._sidebar_collapsed else "panel_left", muted, 17))
        self.btn_home.setIconSize(QSize(16, 16))
        self.btn_home.setIcon(make_icon("home", muted, 16))
        self.btn_home_mini.setIcon(make_icon("home", muted, 18))
        self.btn_prev_loc.setIconSize(QSize(15, 15))
        self.btn_prev_loc.setIcon(make_icon("chevron_left", muted, 15))
        self.btn_next_loc.setIconSize(QSize(15, 15))
        self.btn_next_loc.setIcon(make_icon("chevron_right", "#FFFFFF", 15))
        self.btn_toggle_zone.setIcon(make_icon(zone_icon, muted, 18))
        self.btn_load_data.setIcon(make_icon("database", cyan, 18))
        self.btn_home_load_data.setIconSize(QSize(16, 16))
        self.btn_home_load_data.setIcon(make_icon("database", cyan, 16))
        self.btn_finish.setIcon(make_icon("check", "#FFFFFF", 18))
        if hasattr(self, "btn_session_refresh"):
            self.btn_session_refresh.setIcon(make_icon("refresh", subtle_ref, 15))
        if hasattr(self, "btn_reset_col_filters"):
            self.btn_reset_col_filters.setIcon(make_icon("filter", cyan, 14))
        if hasattr(self, "btn_bulk_del"):
            self.btn_bulk_del.setIcon(make_icon("trash", "#FFFFFF", 14))
        theme_ic = make_icon("sun" if dark else "moon", muted, 17)
        info_ic = make_icon("info", muted, 17)
        self.btn_theme.setIcon(theme_ic)
        self.btn_about.setIcon(info_ic)
        self.btn_home_theme.setIcon(theme_ic)
        self.btn_home_about.setIcon(info_ic)

    def _open_column_filter_popup(self, col: int, sec_rect) -> None:
        if not self.current_session:
            return
        vals = self.scan_model.unique_values_for_column(col)
        col_title = ScanTableModel.HEADERS[col] if 0 <= col < len(ScanTableModel.HEADERS) else ""
        popup = ExcelColumnFilterPopup(
            col=col,
            col_title=col_title,
            value_counts=vals,
            active_allowed=self.scan_model.active_allowed_for_col(col),
            any_filter_active=self.scan_model.has_active_filters(),
            is_numeric=(col in (COL_QTY, COL_LSP)),
            dark_mode=getattr(self, "_dark_mode", False),
            parent=self,
        )
        popup.filter_applied.connect(self._on_column_filter_applied)
        popup.sort_requested.connect(self._on_column_sort_requested)
        popup.clear_all_requested.connect(self._clear_filters)
        if hasattr(popup, "popup_closed") and hasattr(self.table_view.filter_header, "notify_popup_closed"):
            popup.popup_closed.connect(self.table_view.filter_header.notify_popup_closed)
        self._active_filter_popup = popup
        global_pt = self.table_view.filter_header.mapToGlobal(sec_rect.bottomLeft())
        popup.show_below(global_pt)

    def _on_column_filter_applied(self, col: int, allowed) -> None:
        self.scan_model.set_column_filter(col, allowed)
        self._sync_filter_header_ui()
        self._update_kpis()
        if self.scan_model.has_active_filters():
            vis_items = self.scan_model.visible_items()
            vis_qty = sum(float(it.get("quantity") or 0) for it in vis_items)
            tot = len(self.scan_model.all_items())
            self._set_scan_status(
                f"Фильтр активен: показано {len(vis_items)} из {tot} строк (Шт: {fmt_qty(vis_qty)})",
                "#107C41",
            )
        else:
            self._set_scan_status("Готов к сканированию")
        self.inp_barcode.setFocus()

    def _on_column_sort_requested(self, col: int, ascending: bool) -> None:
        self.scan_model.sort_by_column(col, ascending)
        self._sync_filter_header_ui()
        self.inp_barcode.setFocus()

    def _sync_filter_header_ui(self) -> None:
        active_cols = self.scan_model.active_filter_cols()
        sort_col, sort_asc = self.scan_model.sort_state()
        self.table_view.filter_header.set_filter_state(active_cols, sort_col, sort_asc)
        has_any = bool(active_cols) or (sort_col is not None)
        self.btn_reset_col_filters.setVisible(has_any)
        # Sync unknown KPI chip state with Status column filter
        st_allowed = self.scan_model.active_allowed_for_col(COL_STATUS)
        self.kpi_unk.blockSignals(True)
        self.kpi_unk.setChecked(st_allowed == {"Не найден"})
        self.kpi_unk.blockSignals(False)

    def _field_lbl(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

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
        if self.current_session and self.stack.currentWidget() == self.page_session:
            self.inp_barcode.setFocus()

    def _run_forced_upload(self) -> None:
        if not self.current_session or self._force_uploading:
            return
        self._force_uploading = True
        sid = self.current_session["session_id"]

        def _ok(_res: dict) -> None:
            self._force_uploading = False
            self._set_scan_status("Сеанс автоматически загружен в бот (по команде контроля)", "#15803D")
            self._show_alert("Сеанс автоматически загружен в бот (по команде контроля).", "success", title="Выгрузка завершена")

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
            if res.get("status") == "offline":
                self._set_session_offline(True)
                return
            self._set_session_offline(False)
            self._synced_session_id = sid
            self._synced_item_sigs = cur_sigs
            if res.get("deleted"):
                try:
                    core_engine.delete_session(sid)
                except Exception:
                    pass
                self._go_home()
                self._show_alert("Сеанс закрыт и очищен старшим аудитором.", "warning")
                return
            if res.get("branch_closed"):
                self._go_home()
                self._show_alert("Филиал закрыт администратором. Сканирование остановлено.", "warning")
                return
            if res.get("force_upload") and not self._force_uploading:
                self._run_forced_upload()
            a_msg = str(res.get("admin_msg") or "").strip()
            a_mid = int(res.get("admin_msg_id") or 0)
            if a_msg and a_mid > self._last_dismissed_msg_id and a_mid != self._current_admin_msg_id:
                self._current_admin_msg_id = a_mid
                self._show_alert(
                    a_msg,
                    level="danger",
                    title="Сообщение от старшего аудитора",
                    key=f"admin_msg_{a_mid}",
                    on_close=self._dismiss_admin_msg,
                )
                try:
                    QApplication.beep()
                except Exception:
                    pass

        def _err(_e: str) -> None:
            self._live_sync_in_progress = False
            self._set_session_offline(True)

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
        if self.current_session:
            self._set_session_offline(status == "offline")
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

        self.lbl_session_branch.setText(str(sess.get("branch") or ""))
        self.lbl_session_pill.setText(
            f"{sess.get('target_dept') or 'Все отделы'}  •  {sess['employee']}"
        )

        self._update_location_controls()
        self._refresh_filter_dropdowns()
        self._update_kpis()

        self._undo_stack.clear()
        self._force_uploading = False
        self._synced_session_id = None
        self._synced_item_sigs = {}
        self._update_live_banner(animate=False)
        QTimer.singleShot(800, self._run_live_heartbeat)
        if hasattr(self, "lbl_win_session"):
            self.lbl_win_session.setText(f"{sess.get('branch', '')}  |  {sess.get('employee', '')}  |  {sess.get('shelf', '')}")
        self.stack.setCurrentWidget(self.page_session)
        self._scroll_to_bottom()
        self._set_scan_status("Готов к сканированию")
        self.inp_barcode.setFocus()

    def _go_home(self) -> None:
        self._set_session_offline(False)
        self.current_session = None
        self._undo_stack.clear()
        self.live_banner.set_idle()
        self.live_banner.set_undo_enabled(False, 0)
        self._clear_filters(silent=True)
        if hasattr(self, "lbl_win_session"):
            self.lbl_win_session.setText("Сеанс не открыт")
        if hasattr(self, "lbl_win_status"):
            self.lbl_win_status.setText("Готов к работе")
        self.stack.setCurrentWidget(self.page_home)
        self._reload_meta_ui(preserve_selection=True)

    def _update_location_controls(self) -> None:
        if not self.current_session:
            return
        zone = (self.current_session.get("zone") or "ZAL").upper()
        shelf = self.current_session.get("shelf") or "A-1"
        prefix = self.current_session.get("loc_prefix") or "A"
        num = int(self.current_session.get("loc_num") or 1)

        self._sync_loc_badge_text()
        if hasattr(self, "lbl_win_session") and self.current_session:
            self.lbl_win_session.setText(f"{self.current_session.get('branch', '')}  |  {self.current_session.get('employee', '')}  |  {shelf}")
        if zone == "SKLAD":
            self.btn_prev_loc.setEnabled(False)
            self.btn_next_loc.setEnabled(False)
            self.btn_next_loc.setText("—")
            self.btn_toggle_zone.setText("" if self._sidebar_collapsed else "  Вернуться в зал")
        else:
            self.btn_prev_loc.setEnabled(num > 1)
            self.btn_next_loc.setEnabled(True)
            self.btn_next_loc.setText(f"{prefix}-{num + 1}")
            self.btn_toggle_zone.setText("" if self._sidebar_collapsed else "  Перейти на склад")
        self._refresh_sidebar_icons()

    def _change_loc(self, action: str, prefix: Optional[str] = None) -> None:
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
        if self.stack.currentWidget() is self.page_session and self.current_session:
            hh = self.table_view.filter_header
            sec_x = hh.sectionViewportPosition(COL_NAME)
            sec_w = hh.sectionSize(COL_NAME)
            self._open_column_filter_popup(COL_NAME, QRect(sec_x, 0, sec_w, hh.height()))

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
        real_n = self.scan_model.real_row_count()
        if real_n > 0:
            self.table_view.setFocus()
            self.table_view.focus_cell(real_n - 1, COL_QTY, select=True)

    def _jump_to_table_bottom(self) -> None:
        real_n = self.scan_model.real_row_count()
        if real_n > 0:
            self.table_view.setFocus()
            self.table_view.focus_cell(real_n - 1, COL_BC, select=True)

    def _schedule_smart_sync(self) -> None:
        if self.current_session and not self._smart_sync_timer.isActive():
            self._smart_sync_timer.start(random.randint(3_000, 5_000))

    def _add_filter_dropdown_item(self, item: dict) -> None:
        # Column filter values are computed on-demand when user clicks a header dropdown (pure O(1) during scan!)
        return

    def _refresh_filter_dropdowns(self) -> None:
        self._sync_filter_header_ui()

    def _has_active_filters(self) -> bool:
        return self.scan_model.has_active_filters()

    def _on_toggle_unknown_filter(self, checked: bool) -> None:
        if checked:
            self.scan_model.set_column_filter(COL_STATUS, {"Не найден"})
        else:
            if self.scan_model.active_allowed_for_col(COL_STATUS) == {"Не найден"}:
                self.scan_model.set_column_filter(COL_STATUS, None)
        self._sync_filter_header_ui()
        self._update_kpis()
        self.inp_barcode.setFocus()

    def _apply_filters(self) -> None:
        self._sync_filter_header_ui()
        self._update_kpis()

    def _clear_filters(self, silent: bool = False) -> None:
        self.scan_model.clear_all_filters()
        self._sync_filter_header_ui()
        if not silent:
            self._update_kpis()
            self.inp_barcode.setFocus()
