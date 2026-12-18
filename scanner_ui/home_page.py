"""Стартовая страница терминала: выбор филиала, отдела, зоны, букв A–Z и последние сеансы."""

from pathlib import Path
from typing import Any, Dict, List

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import core_engine
from date_picker import ModernDateEdit
from scanner_ui.constants import APP_VERSION, DEPARTMENTS, LETTERS, fmt_qty
from ui_icons import make_brand_pixmap, make_icon


class HomePageMixin:
    def _build_home_page(self) -> QWidget:
        home_wrap = QWidget()
        hw_lay = QVBoxLayout(home_wrap)
        hw_lay.setContentsMargins(0, 0, 0, 0)
        hw_lay.setSpacing(0)

        top = QFrame()
        top.setObjectName("TopHeader")
        top.setFixedHeight(42)
        h_lay = QHBoxLayout(top)
        h_lay.setContentsMargins(12, 4, 12, 4)
        h_lay.setSpacing(8)

        logo = QLabel()
        logo.setObjectName("LogoBadge")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(28, 28)
        logo.setPixmap(make_brand_pixmap("child", 28))
        title = QLabel("InverScan")
        title.setObjectName("BrandTitle")
        lbl_ver = QLabel(f"v{APP_VERSION}")
        lbl_ver.setObjectName("BrandSub")

        self.lbl_catalog_pill = QLabel("База: 0 поз.")
        self.lbl_catalog_pill.setObjectName("StatusPill")

        self.btn_home_load_data = QPushButton("  Загрузить Data")
        self.btn_home_load_data.setFixedHeight(26)
        self.btn_home_load_data.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home_load_data.clicked.connect(self._on_import_catalog)

        self.btn_home_theme = QPushButton()
        self.btn_home_theme.setObjectName("IconBtn")
        self.btn_home_theme.setFixedSize(28, 28)
        self.btn_home_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home_theme.setToolTip("Тёмная / светлая тема")
        self.btn_home_theme.clicked.connect(self._toggle_dark_mode)

        self.btn_home_about = QPushButton()
        self.btn_home_about.setObjectName("IconBtn")
        self.btn_home_about.setFixedSize(28, 28)
        self.btn_home_about.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home_about.setToolTip("О программе")
        self.btn_home_about.clicked.connect(self._show_about_dialog)

        h_lay.addWidget(logo)
        h_lay.addWidget(title)
        h_lay.addWidget(lbl_ver)
        h_lay.addSpacing(8)
        h_lay.addWidget(self.lbl_catalog_pill)
        h_lay.addStretch(1)
        h_lay.addWidget(self.btn_home_load_data)
        h_lay.addWidget(self.btn_home_theme)
        h_lay.addWidget(self.btn_home_about)
        self._top_header = top
        self._top_header.installEventFilter(self)
        hw_lay.addWidget(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        container.setMinimumWidth(940)
        container.setMinimumHeight(560)
        root_lay = QVBoxLayout(container)
        root_lay.setContentsMargins(12, 10, 12, 12)
        root_lay.setSpacing(10)

        # Crash Auto-Resume Card
        self.resume_card = QFrame()
        self.resume_card.setObjectName("ResumeCard")
        self.resume_card.setVisible(False)
        r_lay = QHBoxLayout(self.resume_card)
        r_lay.setContentsMargins(14, 10, 14, 10)
        self.lbl_resume_info = QLabel("")
        self.lbl_resume_info.setObjectName("ResumeInfo")
        self.btn_resume_go = QPushButton(" Продолжить")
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
        left_card.setFixedWidth(420)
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
            btn = QPushButton(f" {d_name}")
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
        self.btn_zone_zal = QPushButton(" Зал (по стеллажам)")
        self.btn_zone_zal.setObjectName("ToggleBtn")
        self.btn_zone_zal.setCheckable(True)
        self.btn_zone_zal.setChecked(True)
        self.btn_zone_zal.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zone_zal.clicked.connect(lambda: self._select_zone("ZAL"))

        self.btn_zone_sklad = QPushButton(" Склад (без стеллажей)")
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
        self.lbl_taken_info.setObjectName("TakenInfo")
        self.lbl_taken_info.setWordWrap(True)
        self.lbl_taken_info.setVisible(False)
        z_lay.addWidget(self.lbl_taken_info)

        l_lay.addWidget(self.zal_panel)

        l_lay.addWidget(self._field_lbl("Дата"))
        self.date_edit = ModernDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setDate(QDate.currentDate())
        l_lay.addWidget(self.date_edit)

        self.btn_start_session = QPushButton(" Начать сеанс")
        self.btn_start_session.setObjectName("PrimaryBlue")
        self.btn_start_session.setFixedHeight(32)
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
        hw_lay.addWidget(scroll, 1)
        return home_wrap

    def _reload_meta_ui(self, preserve_selection: bool = False) -> None:
        self.meta = core_engine.get_meta()
        cnt = self.meta.get("product_count", 0)
        upd = self.meta.get("last_catalog_update", "")
        pill_txt = f"База: {cnt:,} поз.".replace(",", " ")
        if upd:
            pill_txt += f" ({upd})"
        self.lbl_catalog_pill.setText(pill_txt)
        if hasattr(self, "lbl_sb_catalog"):
            self.lbl_sb_catalog.setText(pill_txt)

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

    def _refresh_home_icons(self) -> None:
        dark = getattr(self, "_dark_mode", False)
        muted = "#94A3B8" if dark else "#475569"
        dept_icon_map = {
            "FMCG": "dept_fmcg",
            "Игрушки + Канцтовары": "dept_toys",
            "Одежда и обувь": "dept_apparel",
            "Все отделы": "dept_all",
        }
        for name, btn in getattr(self, "dept_buttons", {}).items():
            ic_name = dept_icon_map.get(name, "dept_all")
            btn.setIcon(make_icon(ic_name, "#FFFFFF" if btn.isChecked() else muted, 15))
        if hasattr(self, "btn_zone_zal"):
            self.btn_zone_zal.setIcon(make_icon("store", "#FFFFFF" if self.btn_zone_zal.isChecked() else muted, 15))
        if hasattr(self, "btn_zone_sklad"):
            self.btn_zone_sklad.setIcon(make_icon("warehouse", "#FFFFFF" if self.btn_zone_sklad.isChecked() else muted, 15))
        if hasattr(self, "btn_start_session"):
            self.btn_start_session.setIcon(make_icon("play", "#FFFFFF", 14))
        if hasattr(self, "btn_resume_go"):
            self.btn_resume_go.setIcon(make_icon("play", "#FFFFFF", 13))

    def _select_dept(self, dept_name: str) -> None:
        self.selected_dept = dept_name
        for name, btn in self.dept_buttons.items():
            btn.setChecked(name == dept_name)
        self._refresh_home_icons()
        self._refresh_taken_letters()

    def _select_zone(self, zone: str) -> None:
        self.selected_zone = zone
        self.btn_zone_zal.setChecked(zone == "ZAL")
        self.btn_zone_sklad.setChecked(zone == "SKLAD")
        self._refresh_home_icons()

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
                if is_taken:
                    btn.setChecked(False)
                btn.setEnabled(not is_taken)
                btn.setCursor(
                    Qt.CursorShape.ForbiddenCursor if is_taken else Qt.CursorShape.PointingHandCursor
                )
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
            self.btn_start_session.setText(" Начать сеанс")
            self._open_session(sess["session_id"])

        def _err(err: str) -> None:
            self.btn_start_session.setEnabled(True)
            self.btn_start_session.setText(" Начать сеанс")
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
        self.btn_load_data.setText("" if self._sidebar_collapsed else "  Загрузка...")
        self.btn_home_load_data.setEnabled(False)
        self.btn_home_load_data.setText("  Загрузка...")
        self._show_alert("Импорт базы товаров...", "info", auto_hide_ms=0)

        def _ok(total: int) -> None:
            self.btn_load_data.setEnabled(True)
            self.btn_load_data.setText("" if self._sidebar_collapsed else "  Загрузить Data")
            self.btn_home_load_data.setEnabled(True)
            self.btn_home_load_data.setText("  Загрузить Data")
            self._reload_meta_ui(preserve_selection=True)
            self._refresh_open_session_items()
            self._show_alert(f"База товаров загружена: {total:,} поз. Неизвестные строки перепроверены.".replace(",", " "), "success")

        def _err(err: str) -> None:
            self.btn_load_data.setEnabled(True)
            self.btn_load_data.setText("" if self._sidebar_collapsed else "  Загрузить Data")
            self.btn_home_load_data.setEnabled(True)
            self.btn_home_load_data.setText("  Загрузить Data")
            self._show_alert(f"Ошибка загрузки файла: {err}", "danger")

        self._start_worker(core_engine.import_catalog_file, _ok, _err, Path(path_str))
