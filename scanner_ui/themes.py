"""Классические темы Windows (Variant B — Light и Dark, включая стиль занятых букв A–Z)."""

APP_QSS = """
QMainWindow, QDialog, QMessageBox, QWidget#CentralRoot {
    background-color: #F0F0F0;
    color: #1F1F1F;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9pt;
}
QWidget {
    color: #1F1F1F;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9pt;
}
QScrollArea {
    background-color: #F0F0F0;
    border: none;
}
QFrame#TopHeader, QFrame#RibbonBar {
    background-color: #F5F5F5;
    border-bottom: 1px solid #C8C8C8;
}
QFrame#Sidebar {
    background-color: #EAEAEA;
    border-right: 1px solid #C8C8C8;
}
QFrame#WinStatusBar {
    background-color: #EAEAEA;
    border-top: 1px solid #C8C8C8;
}
QLabel#StatusPane {
    color: #333333;
    font-size: 8.5pt;
    padding: 0 8px;
}
QFrame#StatusSep {
    background-color: #C8C8C8;
    max-width: 1px;
    min-width: 1px;
}
QFrame#SidebarCard {
    background-color: #FFFFFF;
    border: 1px solid #C8C8C8;
    border-radius: 2px;
}
QFrame#LocCard {
    background-color: #E8F5EE;
    border: 1px solid #86C7A3;
    border-radius: 2px;
}
QFrame#SidebarDivider {
    background: #C8C8C8;
    max-height: 1px;
    min-height: 1px;
}
QLabel#LogoBadge {
    background-color: #107C41;
    color: #FFFFFF;
    border: 1px solid #0B5A2E;
    font-weight: 800;
    font-size: 9.5pt;
    border-radius: 2px;
}
QLabel#BrandTitle {
    color: #111827;
    font-size: 10.5pt;
    font-weight: 700;
}
QLabel#BrandSub {
    color: #555555;
    font-size: 8pt;
    font-weight: 500;
}
QLabel#NavSection {
    color: #555555;
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.6px;
}
QLabel#StatusPill {
    background-color: #FFFFFF;
    color: #333333;
    border: 1px solid #C8C8C8;
    border-radius: 2px;
    padding: 3px 8px;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#LocBadge {
    color: #0B5A2E;
    font-size: 14pt;
    font-weight: 800;
}
QLabel#LocBadge[compact="true"] {
    font-size: 9pt;
    font-weight: 800;
    padding: 0px;
}
QLabel#KpiChip, QPushButton#KpiChip {
    background-color: #FFFFFF;
    color: #1F1F1F;
    border: 1px solid #B8B8B8;
    border-radius: 2px;
    padding: 3px 8px;
    min-height: 20px;
    font-size: 8.5pt;
    font-weight: 700;
}
QPushButton#KpiChip:hover {
    background-color: #FEE2E2;
    border-color: #DC2626;
    color: #991B1B;
}
QPushButton#KpiChip:checked, QPushButton#KpiChipWarn:checked {
    background-color: #B91C1C;
    border-color: #991B1B;
    color: #FFFFFF;
}
QPushButton#KpiChipWarn {
    background-color: #FEE2E2;
    color: #991B1B;
    border: 1px solid #DC2626;
    border-radius: 2px;
    padding: 3px 8px;
    min-height: 20px;
    font-size: 8.5pt;
    font-weight: 700;
}
QPushButton#KpiChipWarn:hover {
    background-color: #FECACA;
}
QFrame#SubBar {
    background-color: #F0F0F0;
    border-bottom: 1px solid #C8C8C8;
}
QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #C8C8C8;
    border-radius: 2px;
}
QFrame#ResumeCard {
    background-color: #E5F1FB;
    border: 1px solid #99C7EB;
    border-radius: 2px;
}
QLabel#CardTitle {
    font-size: 10.5pt;
    font-weight: 700;
    color: #111827;
}
QLabel#FieldLabel {
    color: #333333;
    font-size: 8.5pt;
    font-weight: 700;
}
QFrame#AlertBanner[level="info"] {
    background-color: #E5F1FB;
    border-bottom: 1px solid #99C7EB;
    color: #004578;
}
QFrame#AlertBanner[level="success"] {
    background-color: #E8F5EE;
    border-bottom: 1px solid #86C7A3;
    color: #0B5A2E;
}
QFrame#AlertBanner[level="warning"] {
    background-color: #FFFBEB;
    border-bottom: 1px solid #F59E0B;
    color: #92400E;
}
QFrame#AlertBanner[level="danger"] {
    background-color: #FEE2E2;
    border-bottom: 1px solid #DC2626;
    color: #991B1B;
}
QPushButton {
    background-color: #E1E1E1;
    color: #1F1F1F;
    border: 1px solid #ADADAD;
    border-radius: 2px;
    padding: 4px 10px;
    min-height: 22px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #E5F1FB;
    border-color: #0078D7;
}
QPushButton:pressed {
    background-color: #CCE4F7;
    border-color: #005499;
}
QPushButton:disabled {
    background-color: #EAEAEA;
    color: #8A8A8A;
    border-color: #CCCCCC;
}
QPushButton#NavPill {
    background: transparent;
    color: #1F1F1F;
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 6px 8px;
    text-align: left;
    font-size: 9pt;
    font-weight: 600;
}
QPushButton#NavPill:hover {
    background: #DCDCDC;
    border-color: #C8C8C8;
}
QPushButton#PrimaryBlue {
    background-color: #005A9E;
    color: #FFFFFF;
    border: 1px solid #004578;
    border-radius: 2px;
    padding: 5px 10px;
    font-weight: 700;
}
QPushButton#PrimaryBlue:hover {
    background-color: #006CBE;
}
QPushButton#PrimaryBlue:disabled {
    background-color: #A0C4E2;
    border-color: #8FB4D4;
    color: #F0F6FA;
}
QPushButton#ExcelGreen {
    background-color: #107C41;
    color: #FFFFFF;
    border: 1px solid #0B5A2E;
    border-radius: 2px;
    padding: 7px 10px;
    font-weight: 700;
}
QPushButton#ExcelGreen:hover {
    background-color: #14944E;
}
QPushButton#DangerBtn {
    background-color: #B91C1C;
    color: #FFFFFF;
    border: 1px solid #991B1B;
    border-radius: 2px;
    padding: 3px 10px;
    font-weight: 700;
}
QPushButton#DangerBtn:hover {
    background-color: #DC2626;
}
QPushButton#IconBtn {
    background: transparent;
    color: #444444;
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 0px;
    min-height: 0px;
    font-weight: 700;
}
QPushButton#NavPill[collapsed="true"],
QPushButton#ExcelGreen[collapsed="true"] {
    padding: 0px;
    text-align: center;
    min-height: 32px;
    max-height: 32px;
}

QPushButton#IconBtn:hover {
    background: #DCDCDC;
    border-color: #B8B8B8;
    color: #111111;
}
QPushButton#ToggleBtn {
    background-color: #F5F5F5;
    color: #1F1F1F;
    border: 1px solid #B8B8B8;
    border-radius: 2px;
    padding: 5px 8px;
    font-weight: 600;
}
QPushButton#ToggleBtn:hover {
    background-color: #E5F1FB;
    border-color: #0078D7;
}
QPushButton#ToggleBtn:checked {
    background-color: #107C41;
    color: #FFFFFF;
    border-color: #0B5A2E;
}
QPushButton#LetterBtn {
    background-color: #FFFFFF;
    color: #1F1F1F;
    border: 1px solid #B8B8B8;
    border-radius: 2px;
    padding: 3px 0;
    min-height: 24px;
    font-weight: 700;
    min-width: 28px;
}
QPushButton#LetterBtn:hover {
    background-color: #E5F1FB;
    border-color: #0078D7;
}
QPushButton#LetterBtn:checked {
    background-color: #005A9E;
    color: #FFFFFF;
    border-color: #004578;
}
QPushButton#LetterBtn:disabled,
QPushButton#LetterBtn[taken="true"] {
    background-color: #E2E2E2;
    color: #9A9A9A;
    border: 1px dashed #C0C0C0;
    text-decoration: line-through;
}
QLineEdit, QComboBox, QDateEdit {
    background-color: #FFFFFF;
    color: #1F1F1F;
    border: 1px solid #A0A0A0;
    border-radius: 2px;
    padding: 4px 8px;
    min-height: 20px;
    font-size: 9pt;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
    border: 1px solid #0078D7;
}
QLineEdit#BarcodeInput {
    border: 2px solid #107C41;
    font-family: "Consolas", "Segoe UI", monospace;
    font-size: 10pt;
    font-weight: 700;
    padding: 3px 8px;
}
QLineEdit#BarcodeInput[locked="true"] {
    background-color: #FEF3C7;
    border: 2px solid #D97706;
    color: #92400E;
}
QComboBox::drop-down, QDateEdit::drop-down {
    border-left: 1px solid #C8C8C8;
    background: #EAEAEA;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #1F1F1F;
    border: 1px solid #A0A0A0;
    selection-background-color: #CCE8FF;
    selection-color: #000000;
    outline: 0;
}
QTableView, QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F7F7F7;
    color: #1F1F1F;
    gridline-color: #DCDCDC;
    border: none;
    outline: 0;
}
QHeaderView::section {
    background-color: #EAEAEA;
    color: #222222;
    border: none;
    border-right: 1px solid #C8C8C8;
    border-bottom: 1px solid #B0B0B0;
    padding: 5px 24px 5px 8px;
    font-weight: 700;
    font-size: 8.5pt;
}
QScrollBar:vertical {
    background: #F0F0F0;
    width: 12px;
    border-left: 1px solid #DCDCDC;
}
QScrollBar::handle:vertical {
    background: #C2C2C2;
    min-height: 28px;
    margin: 1px;
}
QScrollBar::handle:vertical:hover { background: #9E9E9E; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #F0F0F0;
    height: 12px;
    border-top: 1px solid #DCDCDC;
}
QScrollBar::handle:horizontal {
    background: #C2C2C2;
    min-width: 28px;
    margin: 1px;
}
QScrollBar::handle:horizontal:hover { background: #9E9E9E; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QToolTip {
    background-color: #FFFFE1;
    color: #000000;
    border: 1px solid #767676;
    padding: 4px 6px;
    font-size: 8.5pt;
}
"""

DARK_QSS = """
QMainWindow, QDialog, QMessageBox, QWidget#CentralRoot {
    background-color: #1E1E1E;
    color: #E5E7EB;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9pt;
}
QWidget {
    color: #E5E7EB;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9pt;
}
QScrollArea {
    background-color: #1E1E1E;
    border: none;
}
QFrame#TopHeader, QFrame#RibbonBar {
    background-color: #2D2D30;
    border-bottom: 1px solid #3E3E42;
}
QFrame#Sidebar {
    background-color: #252526;
    border-right: 1px solid #3E3E42;
}
QFrame#WinStatusBar {
    background-color: #252526;
    border-top: 1px solid #3E3E42;
}
QLabel#StatusPane {
    color: #CCCCCC;
    font-size: 8.5pt;
    padding: 0 8px;
}
QFrame#StatusSep {
    background-color: #3E3E42;
    max-width: 1px;
    min-width: 1px;
}
QFrame#SidebarCard {
    background-color: #1E1E1E;
    border: 1px solid #3E3E42;
    border-radius: 2px;
}
QFrame#LocCard {
    background-color: #162E22;
    border: 1px solid #236B46;
    border-radius: 2px;
}
QFrame#SidebarDivider {
    background: #3E3E42;
    max-height: 1px;
    min-height: 1px;
}
QLabel#LogoBadge {
    background-color: #107C41;
    color: #FFFFFF;
    border: 1px solid #16A34A;
    font-weight: 800;
    font-size: 9.5pt;
    border-radius: 2px;
}
QLabel#BrandTitle {
    color: #F3F4F6;
    font-size: 10.5pt;
    font-weight: 700;
}
QLabel#BrandSub {
    color: #9CA3AF;
    font-size: 8pt;
    font-weight: 500;
}
QLabel#NavSection {
    color: #9CA3AF;
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.6px;
}
QLabel#StatusPill {
    background-color: #1E1E1E;
    color: #D4D4D4;
    border: 1px solid #3E3E42;
    border-radius: 2px;
    padding: 3px 8px;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#LocBadge {
    color: #6EE7B7;
    font-size: 14pt;
    font-weight: 800;
}
QLabel#LocBadge[compact="true"] {
    font-size: 9pt;
    font-weight: 800;
    padding: 0px;
}
QLabel#KpiChip, QPushButton#KpiChip {
    background-color: #1E1E1E;
    color: #F3F4F6;
    border: 1px solid #4D4D52;
    border-radius: 2px;
    padding: 3px 8px;
    min-height: 20px;
    font-size: 8.5pt;
    font-weight: 700;
}
QPushButton#KpiChip:hover {
    background-color: #3F1D1D;
    border-color: #EF4444;
    color: #FCA5A5;
}
QPushButton#KpiChip:checked, QPushButton#KpiChipWarn:checked {
    background-color: #B91C1C;
    border-color: #EF4444;
    color: #FFFFFF;
}
QPushButton#KpiChipWarn {
    background-color: #3F1D1D;
    color: #FCA5A5;
    border: 1px solid #EF4444;
    border-radius: 2px;
    padding: 3px 8px;
    min-height: 20px;
    font-size: 8.5pt;
    font-weight: 700;
}
QPushButton#KpiChipWarn:hover {
    background-color: #552323;
}
QFrame#SubBar {
    background-color: #252526;
    border-bottom: 1px solid #3E3E42;
}
QFrame#Card {
    background-color: #252526;
    border: 1px solid #3E3E42;
    border-radius: 2px;
}
QFrame#ResumeCard {
    background-color: #1C2F4A;
    border: 1px solid #0E639C;
    border-radius: 2px;
}
QLabel#CardTitle {
    font-size: 10.5pt;
    font-weight: 700;
    color: #F3F4F6;
}
QLabel#FieldLabel {
    color: #CCCCCC;
    font-size: 8.5pt;
    font-weight: 700;
}
QFrame#AlertBanner[level="info"] {
    background-color: #1C2F4A;
    border-bottom: 1px solid #0E639C;
    color: #DBEAFE;
}
QFrame#AlertBanner[level="success"] {
    background-color: #162E22;
    border-bottom: 1px solid #236B46;
    color: #D1FAE5;
}
QFrame#AlertBanner[level="warning"] {
    background-color: #3D2C0A;
    border-bottom: 1px solid #B45309;
    color: #FEF3C7;
}
QFrame#AlertBanner[level="danger"] {
    background-color: #3F1D1D;
    border-bottom: 1px solid #B91C1C;
    color: #FEE2E2;
}
QPushButton {
    background-color: #333337;
    color: #E5E7EB;
    border: 1px solid #4D4D52;
    border-radius: 2px;
    padding: 4px 10px;
    min-height: 22px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #3E3E42;
    border-color: #0E639C;
    color: #FFFFFF;
}
QPushButton:pressed {
    background-color: #2A2A2D;
}
QPushButton:disabled {
    background-color: #252526;
    color: #6B7280;
    border-color: #333337;
}
QPushButton#NavPill {
    background: transparent;
    color: #D4D4D4;
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 6px 8px;
    text-align: left;
    font-size: 9pt;
    font-weight: 600;
}
QPushButton#NavPill:hover {
    background: #333337;
    border-color: #4D4D52;
    color: #FFFFFF;
}
QPushButton#PrimaryBlue {
    background-color: #0E639C;
    color: #FFFFFF;
    border: 1px solid #1177BB;
    border-radius: 2px;
    padding: 5px 10px;
    font-weight: 700;
}
QPushButton#PrimaryBlue:hover {
    background-color: #1177BB;
}
QPushButton#PrimaryBlue:disabled {
    background-color: #26465E;
    border-color: #2E526E;
    color: #8BA9C2;
}
QPushButton#ExcelGreen {
    background-color: #107C41;
    color: #FFFFFF;
    border: 1px solid #16A34A;
    border-radius: 2px;
    padding: 7px 10px;
    font-weight: 700;
}
QPushButton#ExcelGreen:hover {
    background-color: #14944E;
}
QPushButton#DangerBtn {
    background-color: #B91C1C;
    color: #FFFFFF;
    border: 1px solid #DC2626;
    border-radius: 2px;
    padding: 3px 10px;
    font-weight: 700;
}
QPushButton#DangerBtn:hover {
    background-color: #DC2626;
}
QPushButton#IconBtn {
    background: transparent;
    color: #A0A0A0;
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 0px;
    min-height: 0px;
    font-weight: 700;
}
QPushButton#NavPill[collapsed="true"],
QPushButton#ExcelGreen[collapsed="true"] {
    padding: 0px;
    text-align: center;
    min-height: 32px;
    max-height: 32px;
}

QPushButton#IconBtn:hover {
    background: #3E3E42;
    border-color: #555558;
    color: #FFFFFF;
}
QPushButton#ToggleBtn {
    background-color: #1E1E1E;
    color: #D4D4D4;
    border: 1px solid #4D4D52;
    border-radius: 2px;
    padding: 5px 8px;
    font-weight: 600;
}
QPushButton#ToggleBtn:hover {
    background-color: #333337;
    border-color: #0E639C;
}
QPushButton#ToggleBtn:checked {
    background-color: #107C41;
    color: #FFFFFF;
    border-color: #16A34A;
}
QPushButton#LetterBtn {
    background-color: #1E1E1E;
    color: #E5E7EB;
    border: 1px solid #4D4D52;
    border-radius: 2px;
    padding: 3px 0;
    min-height: 24px;
    font-weight: 700;
    min-width: 28px;
}
QPushButton#LetterBtn:hover {
    background-color: #333337;
    border-color: #0E639C;
}
QPushButton#LetterBtn:checked {
    background-color: #0E639C;
    color: #FFFFFF;
    border-color: #1177BB;
}
QPushButton#LetterBtn:disabled,
QPushButton#LetterBtn[taken="true"] {
    background-color: #18181A;
    color: #555558;
    border: 1px dashed #333337;
    text-decoration: line-through;
}
QLineEdit, QComboBox, QDateEdit {
    background-color: #1E1E1E;
    color: #F3F4F6;
    border: 1px solid #4D4D52;
    border-radius: 2px;
    padding: 4px 8px;
    min-height: 20px;
    font-size: 9pt;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
    border: 1px solid #0E639C;
}
QLineEdit#BarcodeInput {
    border: 2px solid #16A34A;
    font-family: "Consolas", "Segoe UI", monospace;
    font-size: 10pt;
    font-weight: 700;
    padding: 3px 8px;
}
QLineEdit#BarcodeInput[locked="true"] {
    background-color: #3D2C0A;
    border: 2px solid #F59E0B;
    color: #FEF3C7;
}
QComboBox::drop-down, QDateEdit::drop-down {
    border-left: 1px solid #3E3E42;
    background: #2D2D30;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #252526;
    color: #F3F4F6;
    border: 1px solid #4D4D52;
    selection-background-color: #094771;
    selection-color: #FFFFFF;
    outline: 0;
}
QTableView, QTableWidget {
    background-color: #1E1E1E;
    alternate-background-color: #232325;
    color: #E5E7EB;
    gridline-color: #333337;
    border: none;
    outline: 0;
}
QHeaderView::section {
    background-color: #2D2D30;
    color: #CCCCCC;
    border: none;
    border-right: 1px solid #3E3E42;
    border-bottom: 1px solid #4D4D52;
    padding: 5px 24px 5px 8px;
    font-weight: 700;
    font-size: 8.5pt;
}
QScrollBar:vertical {
    background: #1E1E1E;
    width: 12px;
    border-left: 1px solid #333337;
}
QScrollBar::handle:vertical {
    background: #424245;
    min-height: 28px;
    margin: 1px;
}
QScrollBar::handle:vertical:hover { background: #5A5A5E; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #1E1E1E;
    height: 12px;
    border-top: 1px solid #333337;
}
QScrollBar::handle:horizontal {
    background: #424245;
    min-width: 28px;
    margin: 1px;
}
QScrollBar::handle:horizontal:hover { background: #5A5A5E; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QToolTip {
    background-color: #252526;
    color: #F3F4F6;
    border: 1px solid #4D4D52;
    padding: 4px 6px;
    font-size: 8.5pt;
}
"""
