"""Живая лента последнего скана (вспышка 280мс, счётчик серии повторов и кнопка Ctrl+Z)."""

from typing import Any, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from scanner_ui.constants import fmt_qty
from ui_icons import make_icon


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
        self.btn_undo = QPushButton(" Ctrl+Z")
        self.btn_undo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_undo.setToolTip("Отменить последнее действие (Ctrl+Z)")
        self.btn_undo.setFixedHeight(32)
        self.btn_undo.setEnabled(False)
        self.btn_undo.setStyleSheet(
            """
            QPushButton {
                background: #E1E1E1;
                color: #1F1F1F;
                border: 1px solid #ADADAD;
                border-radius: 2px;
                padding: 0 10px;
                font-size: 8.5pt;
                font-weight: 600;
            }
            QPushButton:hover:enabled {
                background: #E5F1FB;
                border-color: #0078D7;
                color: #005A9E;
            }
            QPushButton:disabled {
                color: #9A9A9A;
                border-color: #CCCCCC;
                background: #EAEAEA;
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

    def _refresh_undo_icon(self) -> None:
        if self.btn_undo.isEnabled():
            col = "#E5E7EB" if self._dark_mode else "#1F2937"
        else:
            col = "#6B7280" if self._dark_mode else "#9CA3AF"
        self.btn_undo.setIcon(make_icon("undo", col, 14))

    def set_undo_enabled(self, enabled: bool, count: int = 0) -> None:
        self.btn_undo.setEnabled(enabled)
        if enabled and count > 0:
            self.btn_undo.setText(f" Ctrl+Z ({count})")
        else:
            self.btn_undo.setText(" Ctrl+Z")
        self._refresh_undo_icon()

    def set_dark_mode(self, dark: bool) -> None:
        self._dark_mode = bool(dark)
        if dark:
            self.btn_undo.setStyleSheet(
                '''
                QPushButton {
                    background: #282D37; color: #E5E7EB; border: 1px solid #3D4556;
                    border-radius: 3px; padding: 0 10px; font-size: 8.5pt; font-weight: 600;
                }
                QPushButton:hover:enabled {
                    background: #323946; border-color: #0EA5E9; color: #FFFFFF;
                }
                QPushButton:disabled {
                    color: #6B7280; border-color: #2C323E; background: #1F232B;
                }
                '''
            )
        else:
            self.btn_undo.setStyleSheet(
                '''
                QPushButton {
                    background: #FFFFFF; color: #1F2937; border: 1px solid #CBD5E1;
                    border-radius: 3px; padding: 0 10px; font-size: 8.5pt; font-weight: 600;
                }
                QPushButton:hover:enabled {
                    background: #F0F9FF; border-color: #0284C7; color: #0C233A;
                }
                QPushButton:disabled {
                    color: #9CA3AF; border-color: #E5E7EB; background: #F3F4F6;
                }
                '''
            )
        self._refresh_undo_icon()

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
        self._apply_frame_style("#1F232B" if self._dark_mode else "#FFFFFF")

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
            rest_col = QColor("#1F232B") if dm else QColor("#FFFFFF")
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
                border-radius: 2px;
                padding: 0 12px;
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
