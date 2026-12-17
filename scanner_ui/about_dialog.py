"""Справочное окно «О программе» для терминала InverScan (v1.1.0)."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from scanner_ui.constants import APP_VERSION


def _detect_dark(parent: Optional[QWidget], dark_arg: Optional[bool]) -> bool:
    if dark_arg is not None:
        return bool(dark_arg)
    if parent is not None:
        for attr in ("_dark_mode", "dark_mode", "is_dark"):
            val = getattr(parent, attr, None)
            if isinstance(val, bool):
                return val
        try:
            return parent.palette().color(QPalette.ColorRole.Window).lightness() < 128
        except Exception:
            pass
    return False


class AboutDialog(QDialog):
    """Справочник по окнам терминала InverScan, данные о версии и заметки релиза."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        dark: Optional[bool] = None,
        **kwargs,
    ) -> None:
        super().__init__(parent)
        if dark is None and "is_dark" in kwargs:
            dark = bool(kwargs["is_dark"])
        is_dark = _detect_dark(parent, dark)

        self.setWindowTitle(f"О программе InverScan v{APP_VERSION}")
        self.setMinimumSize(640, 560)
        self.resize(670, 610)
        self.setModal(True)

        card_bg = "#252526" if is_dark else "#FFFFFF"
        border = "#3E3E42" if is_dark else "#D0D7DE"
        text_main = "#E5E7EB" if is_dark else "#1F2937"
        text_muted = "#9CA3AF" if is_dark else "#6B7280"
        accent = "#34D399" if is_dark else "#107C41"
        rel_bg = "#162E22" if is_dark else "#ECFDF5"
        rel_border = "#236B46" if is_dark else "#A7F3D0"

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Заголовок
        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(10)
        badge = QLabel("IS")
        badge.setFixedSize(36, 36)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            "background: #107C41; color: #FFFFFF; border: 1px solid #0B5A2E; "
            "border-radius: 2px; font-size: 11pt; font-weight: 800;"
        )
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        lbl_t = QLabel(f"InverScan v{APP_VERSION}")
        lbl_t.setStyleSheet(f"font-size: 12pt; font-weight: 800; color: {text_main};")
        lbl_sub = QLabel("Терминал скоростного офлайн-сканирования и инвентаризации (справочник по разделам)")
        lbl_sub.setStyleSheet(f"font-size: 8.5pt; color: {text_muted};")
        title_box.addWidget(lbl_t)
        title_box.addWidget(lbl_sub)
        hdr_row.addWidget(badge)
        hdr_row.addLayout(title_box, 1)
        root.addLayout(hdr_row)

        # Форматированный справочник
        browser = QTextBrowser(self)
        browser.setOpenExternalLinks(False)
        browser.setFrameShape(QFrame.Shape.Box)
        browser.setStyleSheet(
            f"QTextBrowser {{ background: {card_bg}; color: {text_main}; "
            f"border: 1px solid {border}; border-radius: 2px; padding: 10px 14px; "
            f"font-family: 'Segoe UI', Tahoma, sans-serif; font-size: 9pt; }}"
        )

        html = f"""
        <style>
          body {{ color: {text_main}; font-family: 'Segoe UI', Tahoma, sans-serif; font-size: 9pt; line-height: 1.45; }}
          h3 {{ color: {accent}; font-size: 9.8pt; margin: 10px 0 3px 0; }}
          p {{ margin: 0 0 8px 0; }}
          .rel {{ background: {rel_bg}; border: 1px solid {rel_border}; padding: 8px 11px; margin-top: 8px; }}
          .rel-title {{ color: {accent}; font-weight: 700; font-size: 9.2pt; margin-bottom: 4px; }}
          ul {{ margin: 3px 0 2px 16px; padding: 0; }}
          li {{ margin-bottom: 3px; }}
        </style>

        <h3 style="margin-top: 2px;">1. Главный экран и запуск сеанса</h3>
        <p>
          Подготовка терминала к началу ревизии: выбор открытого филиала, имени сотрудника, целевого отдела, даты и рабочей зоны (Зал или Склад).
          Серверная блокировка букв A-Z исключает одновременный подсчет одного и того же стеллажа двумя сотрудниками.
          История локальных сеансов и автовосстановление позволяют безопасно вернуться к работе после перезагрузки ПК или отключения питания.
        </p>

        <h3>2. Панель сканирования и защиты</h3>
        <p>
          Работает поверх локальной базы SQLite WAL с мгновенным поиском по каталогу 150 000+ позиций даже при полном отсутствии интернета.
          Поддерживает автоматическое исправление раскладки клавиатуры, распознавание коробочных QR-кодов, быстрый ввод количества (*число) и массовую вставку из Excel.
          Встроенные защиты блокируют случайное сканирование штрихкода в ячейку количества и предупреждают звуковым сигналом при чужом отделе или неизвестном товаре.
        </p>

        <h3>3. Таблица сканов и Excel-фильтры</h3>
        <p>
          Виртуализированная таблица плавно обрабатывает десятки тысяч строк без зависаний и поддерживает пошаговую отмену действий (Ctrl+Z до 50 шагов).
          В шапке каждого столбца доступны полноценные фильтры и естественная сортировка в стиле Excel с поиском по тексту и числам.
          Верхняя панель показателей в реальном времени считает строки, штуки, сумму ЛСП и позволяет в один клик отфильтровать неизвестные позиции.
        </p>

        <h3>4. Синхронизация и выгрузка результатов</h3>
        <p>
          Фоновый обмен передает все изменения на облачный сервер каждые 3-5 секунд для отображения прогресса в панели старшего аудитора.
          Кнопка «Закончить пересчет» отправляет итоговый пакет в бот без дублирования, а при досканировании пропущенных полок данные обновляются автоматически.
          При необходимости локальную таблицу в любой момент можно сохранить в отдельный файл Excel.
        </p>

        <div class="rel">
          <div class="rel-title">Что нового в релизе v{APP_VERSION}</div>
          <ul>
            <li>Обновленное справочное окно с полным описанием разделов терминала и единой нумерацией релиза 1.1.0.</li>
            <li>Улучшена совместимость с тихой довыгрузкой терминалов из InverScan Control перед формированием сверки 1С.</li>
            <li>Корректная повторная синхронизация при досканировании пропущенных позиций и офлайн-редактировании уже выгруженных сеансов.</li>
          </ul>
        </div>
        """
        browser.setHtml(html)
        root.addWidget(browser, 1)

        # Нижняя строка: мелкий шрифт с автором и версией + кнопка Закрыть
        ftr = QHBoxLayout()
        ftr.setSpacing(8)
        lbl_meta = QLabel(
            f"Версия: {APP_VERSION}  •  Автор: Джураев Сардор (Старший аудитор)  •  © 2026 InverScan Platform"
        )
        lbl_meta.setStyleSheet(f"color: {text_muted}; font-size: 8pt;")
        btn_close = QPushButton("Закрыть")
        btn_close.setFixedWidth(96)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        ftr.addWidget(lbl_meta, 1)
        ftr.addWidget(btn_close)
        root.addLayout(ftr)
