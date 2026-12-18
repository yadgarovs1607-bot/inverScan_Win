"""Корпоративные темы Windows 10/11 (Classic Enterprise — Child: Deep Navy & Cyan, Light / Dark)."""

APP_QSS = """
QMainWindow, QDialog, QMessageBox, QWidget#CentralRoot {
    background-color: #F3F4F6;
    color: #111827;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9pt;
}
QWidget {
    color: #111827;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9pt;
}
QScrollArea {
    background-color: #F3F4F6;
    border: none;
}
QFrame#TopHeader, QFrame#RibbonBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #D1D5DB;
}
QFrame#Sidebar {
    background-color: #ECEFF3;
    border-right: 1px solid #D1D5DB;
}
QFrame#WinStatusBar {
    background-color: #ECEFF3;
    border-top: 1px solid #D1D5DB;
}
QLabel#StatusPane {
    color: #374151;
    font-size: 8.5pt;
    padding: 0 8px;
}
QFrame#StatusSep {
    background-color: #CBD5E1;
    max-width: 1px;
    min-width: 1px;
}
QFrame#SidebarCard {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    border-radius: 3px;
}
QFrame#LocCard {
    background-color: #EFF6FF;
    border: 1px solid #93C5FD;
    border-radius: 3px;
}
QFrame#SidebarDivider {
    background: #D1D5DB;
    max-height: 1px;
    min-height: 1px;
}
QLabel#LogoBadge {
    background: transparent;
    border: none;
}
QLabel#BrandTitle {
    color: #0C233A;
    font-size: 10.5pt;
    font-weight: 700;
}
QLabel#BrandSub {
    color: #4B5563;
    font-size: 8pt;
    font-weight: 500;
}
QLabel#NavSection {
    color: #4B5563;
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.6px;
}
QLabel#SidebarMuted {
    color: #4B5563;
    font-size: 8pt;
    font-weight: 600;
}
QLabel#LocSub {
    color: #0369A1;
    font-size: 7.5pt;
    font-weight: 700;
}
QLabel#StatusPill {
    background-color: #F8FAFC;
    color: #1F2937;
    border: 1px solid #CBD5E1;
    border-radius: 3px;
    padding: 3px 9px;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#LocBadge {
    color: #0C233A;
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
    color: #111827;
    border: 1px solid #CBD5E1;
    border-radius: 3px;
    padding: 3px 9px;
    min-height: 20px;
    font-size: 8.5pt;
    font-weight: 700;
}
QPushButton#KpiChip:hover {
    background-color: #FEF2F2;
    border-color: #DC2626;
    color: #991B1B;
}
QPushButton#KpiChip:checked, QPushButton#KpiChipWarn:checked {
    background-color: #B91C1C;
    border-color: #991B1B;
    color: #FFFFFF;
}
QPushButton#KpiChipWarn {
    background-color: #FEF2F2;
    color: #991B1B;
    border: 1px solid #DC2626;
    border-radius: 3px;
    padding: 3px 9px;
    min-height: 20px;
    font-size: 8.5pt;
    font-weight: 700;
}
QPushButton#KpiChipWarn:hover {
    background-color: #FEE2E2;
}
QFrame#SubBar {
    background-color: #F8FAFC;
    border-bottom: 1px solid #D1D5DB;
}
QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    border-radius: 3px;
}
QFrame#ResumeCard {
    background-color: #EFF6FF;
    border: 1px solid #93C5FD;
    border-radius: 3px;
}
QLabel#ResumeInfo {
    color: #0C233A;
    font-weight: 700;
    background: transparent;
}
QLabel#TakenInfo {
    color: #92400E;
    font-size: 8.5pt;
    font-weight: 600;
    background: transparent;
}
QLabel#CardTitle {
    font-size: 10.5pt;
    font-weight: 700;
    color: #0C233A;
}
QLabel#FieldLabel {
    color: #374151;
    font-size: 8.5pt;
    font-weight: 700;
}
QFrame#AdminMsgBanner {
    background-color: #FEF2F2;
    border-bottom: 2px solid #DC2626;
}
QLabel#AdminMsgText {
    color: #991B1B;
    font-size: 9.5pt;
    font-weight: 700;
    background: transparent;
    border: none;
}
QPushButton#AdminMsgClose {
    background-color: #B91C1C;
    color: #FFFFFF;
    border: 1px solid #991B1B;
    border-radius: 3px;
    padding: 0px;
    min-height: 0px;
}
QPushButton#AdminMsgClose:hover {
    background-color: #DC2626;
}
QFrame#AlertBanner[level="info"] {
    background-color: #EFF6FF;
    border-bottom: 1px solid #93C5FD;
}
QFrame#AlertBanner[level="info"] QLabel {
    color: #0C4A6E;
    font-weight: 600;
    background: transparent;
}
QFrame#AlertBanner[level="success"] {
    background-color: #ECFDF5;
    border-bottom: 1px solid #6EE7B7;
}
QFrame#AlertBanner[level="success"] QLabel {
    color: #065F46;
    font-weight: 600;
    background: transparent;
}
QFrame#AlertBanner[level="warning"] {
    background-color: #FFFBEB;
    border-bottom: 1px solid #F59E0B;
}
QFrame#AlertBanner[level="warning"] QLabel {
    color: #92400E;
    font-weight: 600;
    background: transparent;
}
QFrame#AlertBanner[level="danger"] {
    background-color: #FEF2F2;
    border-bottom: 1px solid #DC2626;
}
QFrame#AlertBanner[level="danger"] QLabel {
    color: #991B1B;
    font-weight: 600;
    background: transparent;
}
QPushButton {
    background-color: #FFFFFF;
    color: #1F2937;
    border: 1px solid #CBD5E1;
    border-radius: 3px;
    padding: 4px 10px;
    min-height: 22px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #F0F9FF;
    border-color: #0284C7;
    color: #0C233A;
}
QPushButton:pressed {
    background-color: #E0F2FE;
    border-color: #0369A1;
}
QPushButton:disabled {
    background-color: #F3F4F6;
    color: #9CA3AF;
    border-color: #E5E7EB;
}
QPushButton#NavPill {
    background: transparent;
    color: #1F2937;
    border: 1px solid transparent;
    border-radius: 3px;
    padding: 6px 8px;
    text-align: left;
    font-size: 9pt;
    font-weight: 600;
}
QPushButton#NavPill:hover {
    background: #DFE5EC;
    border-color: #CBD5E1;
    color: #0C233A;
}
QPushButton#PrimaryBlue {
    background-color: #0284C7;
    color: #FFFFFF;
    border: 1px solid #0369A1;
    border-radius: 3px;
    padding: 5px 12px;
    font-weight: 700;
}
QPushButton#PrimaryBlue:hover {
    background-color: #0369A1;
}
QPushButton#PrimaryBlue:pressed {
    background-color: #075985;
}
QPushButton#PrimaryBlue:disabled {
    background-color: #93C5FD;
    border-color: #93C5FD;
    color: #F8FAFC;
}
QPushButton#ExcelGreen {
    background-color: #107C41;
    color: #FFFFFF;
    border: 1px solid #0B5A2E;
    border-radius: 3px;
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
    border-radius: 3px;
    padding: 3px 10px;
    font-weight: 700;
}
QPushButton#DangerBtn:hover {
    background-color: #DC2626;
}
QPushButton#IconBtn {
    background: transparent;
    color: #4B5563;
    border: 1px solid transparent;
    border-radius: 3px;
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
    background: #DFE5EC;
    border-color: #CBD5E1;
    color: #0C233A;
}
QPushButton#ToggleBtn {
    background-color: #F8FAFC;
    color: #1F2937;
    border: 1px solid #CBD5E1;
    border-radius: 3px;
    padding: 6px 10px;
    font-weight: 600;
    text-align: center;
}
QPushButton#ToggleBtn:hover {
    background-color: #F0F9FF;
    border-color: #0284C7;
    color: #0C233A;
}
QPushButton#ToggleBtn:checked {
    background-color: #0C233A;
    color: #FFFFFF;
    border-color: #0C233A;
}
QPushButton#LetterBtn {
    background-color: #FFFFFF;
    color: #1F2937;
    border: 1px solid #CBD5E1;
    border-radius: 3px;
    padding: 3px 0;
    min-height: 24px;
    font-weight: 700;
    min-width: 28px;
}
QPushButton#LetterBtn:hover {
    background-color: #F0F9FF;
    border-color: #0284C7;
    color: #0C233A;
}
QPushButton#LetterBtn:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #0369A1;
}
QPushButton#LetterBtn:disabled,
QPushButton#LetterBtn[taken="true"] {
    background-color: #E5E7EB;
    color: #9CA3AF;
    border: 1px dashed #CBD5E1;
    text-decoration: line-through;
}
QLineEdit, QComboBox, QDateEdit {
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #CBD5E1;
    border-radius: 3px;
    padding: 4px 8px;
    min-height: 20px;
    font-size: 9pt;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
    border: 1px solid #0284C7;
}
QLineEdit#BarcodeInput {
    border: 2px solid #0284C7;
    font-family: "Consolas", "Segoe UI", monospace;
    font-size: 10pt;
    font-weight: 700;
    padding: 3px 8px;
}
QLineEdit#BarcodeInput:focus {
    border: 2px solid #0EA5E9;
}
QLineEdit#BarcodeInput[locked="true"] {
    background-color: #FEF3C7;
    border: 2px solid #D97706;
    color: #92400E;
}
QComboBox::drop-down, QDateEdit::drop-down {
    border-left: 1px solid #D1D5DB;
    background: #F3F4F6;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #CBD5E1;
    selection-background-color: #E0F2FE;
    selection-color: #0C233A;
    outline: 0;
}
QTableView, QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    color: #111827;
    gridline-color: #E2E8F0;
    border: none;
    outline: 0;
}
QHeaderView::section {
    background-color: #ECEFF3;
    color: #1F2937;
    border: none;
    border-right: 1px solid #D1D5DB;
    border-bottom: 1px solid #CBD5E1;
    padding: 5px 24px 5px 8px;
    font-weight: 700;
    font-size: 8.5pt;
}
QScrollBar:vertical {
    background: #F3F4F6;
    width: 12px;
    border-left: 1px solid #E2E8F0;
}
QScrollBar::handle:vertical {
    background: #CBD5E1;
    min-height: 28px;
    margin: 1px;
    border-radius: 2px;
}
QScrollBar::handle:vertical:hover { background: #94A3B8; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #F3F4F6;
    height: 12px;
    border-top: 1px solid #E2E8F0;
}
QScrollBar::handle:horizontal {
    background: #CBD5E1;
    min-width: 28px;
    margin: 1px;
    border-radius: 2px;
}
QScrollBar::handle:horizontal:hover { background: #94A3B8; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QPushButton#SubtleRefreshBtn {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 0px;
    min-height: 0px;
}
QPushButton#SubtleRefreshBtn:hover {
    background: #E5E9F0;
    border-color: #CBD5E1;
}
QPushButton#SubtleRefreshBtn:pressed {
    background: #D8E0EA;
}
QPushButton#SubtleRefreshBtn:disabled {
    background: transparent;
    border-color: transparent;
}
QPushButton#OfflineRetryBtn {
    background-color: #F3F4F6;
    color: #111827;
    border: 1px solid #CBD5E1;
    border-radius: 3px;
    padding: 6px 16px;
    font-weight: 700;
}
QPushButton#OfflineRetryBtn:hover {
    background-color: #FFFFFF;
    border-color: #0284C7;
    color: #0C233A;
}
QToolTip {
    background-color: #0C233A;
    color: #F8FAFC;
    border: 1px solid #1E3A5F;
    padding: 4px 7px;
    font-size: 8.5pt;
}
"""

DARK_QSS = """
QMainWindow, QDialog, QMessageBox, QWidget#CentralRoot {
    background-color: #181A1F;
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
    background-color: #181A1F;
    border: none;
}
QFrame#TopHeader, QFrame#RibbonBar {
    background-color: #21252D;
    border-bottom: 1px solid #323846;
}
QFrame#Sidebar {
    background-color: #1C2028;
    border-right: 1px solid #323846;
}
QFrame#WinStatusBar {
    background-color: #1C2028;
    border-top: 1px solid #323846;
}
QLabel#StatusPane {
    color: #CBD5E1;
    font-size: 8.5pt;
    padding: 0 8px;
}
QFrame#StatusSep {
    background-color: #323846;
    max-width: 1px;
    min-width: 1px;
}
QFrame#SidebarCard {
    background-color: #181A1F;
    border: 1px solid #323846;
    border-radius: 3px;
}
QFrame#LocCard {
    background-color: #0F2438;
    border: 1px solid #1E4B73;
    border-radius: 3px;
}
QFrame#SidebarDivider {
    background: #323846;
    max-height: 1px;
    min-height: 1px;
}
QLabel#LogoBadge {
    background: transparent;
    border: none;
}
QLabel#BrandTitle {
    color: #F8FAFC;
    font-size: 10.5pt;
    font-weight: 700;
}
QLabel#BrandSub {
    color: #94A3B8;
    font-size: 8pt;
    font-weight: 500;
}
QLabel#NavSection {
    color: #94A3B8;
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.6px;
}
QLabel#SidebarMuted {
    color: #94A3B8;
    font-size: 8pt;
    font-weight: 600;
}
QLabel#LocSub {
    color: #38BDF8;
    font-size: 7.5pt;
    font-weight: 700;
}
QLabel#StatusPill {
    background-color: #181A1F;
    color: #E2E8F0;
    border: 1px solid #323846;
    border-radius: 3px;
    padding: 3px 9px;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#LocBadge {
    color: #7DD3FC;
    font-size: 14pt;
    font-weight: 800;
}
QLabel#LocBadge[compact="true"] {
    font-size: 9pt;
    font-weight: 800;
    padding: 0px;
}
QLabel#KpiChip, QPushButton#KpiChip {
    background-color: #181A1F;
    color: #F1F5F9;
    border: 1px solid #3B4252;
    border-radius: 3px;
    padding: 3px 9px;
    min-height: 20px;
    font-size: 8.5pt;
    font-weight: 700;
}
QPushButton#KpiChip:hover {
    background-color: #3B181B;
    border-color: #EF4444;
    color: #FCA5A5;
}
QPushButton#KpiChip:checked, QPushButton#KpiChipWarn:checked {
    background-color: #B91C1C;
    border-color: #EF4444;
    color: #FFFFFF;
}
QPushButton#KpiChipWarn {
    background-color: #3B181B;
    color: #FCA5A5;
    border: 1px solid #EF4444;
    border-radius: 3px;
    padding: 3px 9px;
    min-height: 20px;
    font-size: 8.5pt;
    font-weight: 700;
}
QPushButton#KpiChipWarn:hover {
    background-color: #4E1F24;
}
QFrame#SubBar {
    background-color: #1C2028;
    border-bottom: 1px solid #323846;
}
QFrame#Card {
    background-color: #1F232B;
    border: 1px solid #323846;
    border-radius: 3px;
}
QFrame#ResumeCard {
    background-color: #0F2438;
    border: 1px solid #0284C7;
    border-radius: 3px;
}
QLabel#ResumeInfo {
    color: #E0F2FE;
    font-weight: 700;
    background: transparent;
}
QLabel#TakenInfo {
    color: #FCD34D;
    font-size: 8.5pt;
    font-weight: 600;
    background: transparent;
}
QLabel#CardTitle {
    font-size: 10.5pt;
    font-weight: 700;
    color: #F8FAFC;
}
QLabel#FieldLabel {
    color: #CBD5E1;
    font-size: 8.5pt;
    font-weight: 700;
}
QFrame#AdminMsgBanner {
    background-color: #3B1519;
    border-bottom: 2px solid #EF4444;
}
QLabel#AdminMsgText {
    color: #FEE2E2;
    font-size: 9.5pt;
    font-weight: 700;
    background: transparent;
    border: none;
}
QPushButton#AdminMsgClose {
    background-color: #B91C1C;
    color: #FFFFFF;
    border: 1px solid #EF4444;
    border-radius: 3px;
    padding: 0px;
    min-height: 0px;
}
QPushButton#AdminMsgClose:hover {
    background-color: #DC2626;
}
QFrame#AlertBanner[level="info"] {
    background-color: #0F2438;
    border-bottom: 1px solid #0284C7;
}
QFrame#AlertBanner[level="info"] QLabel {
    color: #E0F2FE;
    font-weight: 600;
    background: transparent;
}
QFrame#AlertBanner[level="success"] {
    background-color: #102B20;
    border-bottom: 1px solid #16A34A;
}
QFrame#AlertBanner[level="success"] QLabel {
    color: #D1FAE5;
    font-weight: 600;
    background: transparent;
}
QFrame#AlertBanner[level="warning"] {
    background-color: #38280B;
    border-bottom: 1px solid #D97706;
}
QFrame#AlertBanner[level="warning"] QLabel {
    color: #FEF3C7;
    font-weight: 600;
    background: transparent;
}
QFrame#AlertBanner[level="danger"] {
    background-color: #3B1519;
    border-bottom: 1px solid #DC2626;
}
QFrame#AlertBanner[level="danger"] QLabel {
    color: #FEE2E2;
    font-weight: 600;
    background: transparent;
}
QPushButton {
    background-color: #282D37;
    color: #E5E7EB;
    border: 1px solid #3D4556;
    border-radius: 3px;
    padding: 4px 10px;
    min-height: 22px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #323946;
    border-color: #0EA5E9;
    color: #FFFFFF;
}
QPushButton:pressed {
    background-color: #20252E;
}
QPushButton:disabled {
    background-color: #1F232B;
    color: #6B7280;
    border-color: #2C323E;
}
QPushButton#NavPill {
    background: transparent;
    color: #D1D5DB;
    border: 1px solid transparent;
    border-radius: 3px;
    padding: 6px 8px;
    text-align: left;
    font-size: 9pt;
    font-weight: 600;
}
QPushButton#NavPill:hover {
    background: #282D37;
    border-color: #3D4556;
    color: #FFFFFF;
}
QPushButton#PrimaryBlue {
    background-color: #0284C7;
    color: #FFFFFF;
    border: 1px solid #0EA5E9;
    border-radius: 3px;
    padding: 5px 12px;
    font-weight: 700;
}
QPushButton#PrimaryBlue:hover {
    background-color: #0EA5E9;
}
QPushButton#PrimaryBlue:disabled {
    background-color: #1E3A52;
    border-color: #254663;
    color: #7C9CB5;
}
QPushButton#ExcelGreen {
    background-color: #107C41;
    color: #FFFFFF;
    border: 1px solid #16A34A;
    border-radius: 3px;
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
    border-radius: 3px;
    padding: 3px 10px;
    font-weight: 700;
}
QPushButton#DangerBtn:hover {
    background-color: #DC2626;
}
QPushButton#IconBtn {
    background: transparent;
    color: #9CA3AF;
    border: 1px solid transparent;
    border-radius: 3px;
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
    background: #323946;
    border-color: #464F62;
    color: #FFFFFF;
}
QPushButton#ToggleBtn {
    background-color: #181A1F;
    color: #D1D5DB;
    border: 1px solid #3D4556;
    border-radius: 3px;
    padding: 6px 10px;
    font-weight: 600;
    text-align: center;
}
QPushButton#ToggleBtn:hover {
    background-color: #282D37;
    border-color: #0EA5E9;
}
QPushButton#ToggleBtn:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
}
QPushButton#LetterBtn {
    background-color: #181A1F;
    color: #E5E7EB;
    border: 1px solid #3D4556;
    border-radius: 3px;
    padding: 3px 0;
    min-height: 24px;
    font-weight: 700;
    min-width: 28px;
}
QPushButton#LetterBtn:hover {
    background-color: #282D37;
    border-color: #0EA5E9;
}
QPushButton#LetterBtn:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
}
QPushButton#LetterBtn:disabled,
QPushButton#LetterBtn[taken="true"] {
    background-color: #14161B;
    color: #4B5563;
    border: 1px dashed #2B303B;
    text-decoration: line-through;
}
QLineEdit, QComboBox, QDateEdit {
    background-color: #181A1F;
    color: #F3F4F6;
    border: 1px solid #3D4556;
    border-radius: 3px;
    padding: 4px 8px;
    min-height: 20px;
    font-size: 9pt;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
    border: 1px solid #0EA5E9;
}
QLineEdit#BarcodeInput {
    border: 2px solid #0EA5E9;
    font-family: "Consolas", "Segoe UI", monospace;
    font-size: 10pt;
    font-weight: 700;
    padding: 3px 8px;
}
QLineEdit#BarcodeInput[locked="true"] {
    background-color: #38280B;
    border: 2px solid #F59E0B;
    color: #FEF3C7;
}
QComboBox::drop-down, QDateEdit::drop-down {
    border-left: 1px solid #323846;
    background: #21252D;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #1F232B;
    color: #F3F4F6;
    border: 1px solid #3D4556;
    selection-background-color: #0C4A6E;
    selection-color: #FFFFFF;
    outline: 0;
}
QTableView, QTableWidget {
    background-color: #181A1F;
    alternate-background-color: #1D2129;
    color: #E5E7EB;
    gridline-color: #2B313E;
    border: none;
    outline: 0;
}
QHeaderView::section {
    background-color: #21252D;
    color: #CBD5E1;
    border: none;
    border-right: 1px solid #323846;
    border-bottom: 1px solid #3D4556;
    padding: 5px 24px 5px 8px;
    font-weight: 700;
    font-size: 8.5pt;
}
QScrollBar:vertical {
    background: #181A1F;
    width: 12px;
    border-left: 1px solid #2B313E;
}
QScrollBar::handle:vertical {
    background: #3D4556;
    min-height: 28px;
    margin: 1px;
    border-radius: 2px;
}
QScrollBar::handle:vertical:hover { background: #525D73; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #181A1F;
    height: 12px;
    border-top: 1px solid #2B313E;
}
QScrollBar::handle:horizontal {
    background: #3D4556;
    min-width: 28px;
    margin: 1px;
    border-radius: 2px;
}
QScrollBar::handle:horizontal:hover { background: #525D73; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QPushButton#SubtleRefreshBtn {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 0px;
    min-height: 0px;
}
QPushButton#SubtleRefreshBtn:hover {
    background: #2C323E;
    border-color: #3D4556;
}
QPushButton#SubtleRefreshBtn:pressed {
    background: #222732;
}
QPushButton#SubtleRefreshBtn:disabled {
    background: transparent;
    border-color: transparent;
}
QPushButton#OfflineRetryBtn {
    background-color: #181A1F;
    color: #F3F4F6;
    border: 1px solid #4B5563;
    border-radius: 3px;
    padding: 6px 16px;
    font-weight: 700;
}
QPushButton#OfflineRetryBtn:hover {
    background-color: #262B36;
    border-color: #0EA5E9;
    color: #FFFFFF;
}
QToolTip {
    background-color: #262A33;
    color: #F3F4F6;
    border: 1px solid #3D4556;
    padding: 4px 7px;
    font-size: 8.5pt;
}
"""
