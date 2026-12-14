"""
ui_icons.py — Vector monochrome icons (QPainter) + Fusion QPalette helper
Zero external asset or QtSvg dependencies; crisp on HiDPI; eliminates Windows Dark Mode Qt6 artifacts.
"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap


def apply_fusion_palette(app, dark: bool) -> None:
    """Force Fusion style + complete QPalette so Windows 11 Dark/Light theme never leaks artifacts."""
    try:
        app.setStyle("Fusion")
    except Exception:
        pass

    pal = QPalette()
    if dark:
        bg_window = QColor("#0B1120")
        bg_base = QColor("#151E32")
        bg_alt = QColor("#111827")
        bg_btn = QColor("#1E293B")
        fg_main = QColor("#F8FAFC")
        fg_muted = QColor("#94A3B8")
        fg_disabled = QColor("#64748B")
        accent = QColor("#DC2626")
        tip_bg = QColor("#1E293B")
        tip_fg = QColor("#F8FAFC")
    else:
        bg_window = QColor("#F1F5F9")
        bg_base = QColor("#FFFFFF")
        bg_alt = QColor("#F8FAFC")
        bg_btn = QColor("#FFFFFF")
        fg_main = QColor("#0F172A")
        fg_muted = QColor("#475569")
        fg_disabled = QColor("#94A3B8")
        accent = QColor("#2563EB")
        tip_bg = QColor("#0F172A")
        tip_fg = QColor("#F8FAFC")

    pal.setColor(QPalette.ColorRole.Window, bg_window)
    pal.setColor(QPalette.ColorRole.WindowText, fg_main)
    pal.setColor(QPalette.ColorRole.Base, bg_base)
    pal.setColor(QPalette.ColorRole.AlternateBase, bg_alt)
    pal.setColor(QPalette.ColorRole.ToolTipBase, tip_bg)
    pal.setColor(QPalette.ColorRole.ToolTipText, tip_fg)
    pal.setColor(QPalette.ColorRole.Text, fg_main)
    pal.setColor(QPalette.ColorRole.Button, bg_btn)
    pal.setColor(QPalette.ColorRole.ButtonText, fg_main)
    pal.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.Link, accent)
    pal.setColor(QPalette.ColorRole.Highlight, accent)
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    if hasattr(QPalette.ColorRole, "PlaceholderText"):
        pal.setColor(QPalette.ColorRole.PlaceholderText, fg_muted)

    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        pal.setColor(QPalette.ColorGroup.Disabled, role, fg_disabled)

    app.setPalette(pal)


def make_icon(name: str, color: str = "#475569", size: int = 16) -> QIcon:
    """Render a crisp anti-aliased monochrome vector icon on a 24x24 coordinate grid."""
    dpr = 2
    px = size * dpr
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    scale = size / 24.0
    p.scale(scale, scale)

    col = QColor(color)
    pen = QPen(col, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "radio":
        p.setBrush(col)
        p.drawEllipse(QPointF(12, 12), 2.1, 2.1)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(7, 7, 10, 10), 45 * 16, 90 * 16)
        p.drawArc(QRectF(7, 7, 10, 10), 225 * 16, 90 * 16)
        p.drawArc(QRectF(3.5, 3.5, 17, 17), 40 * 16, 100 * 16)
        p.drawArc(QRectF(3.5, 3.5, 17, 17), 220 * 16, 100 * 16)
    elif name == "scale":
        p.drawLine(QPointF(12, 4), QPointF(12, 20))
        p.drawLine(QPointF(8, 20), QPointF(16, 20))
        p.drawLine(QPointF(5, 7.5), QPointF(19, 7.5))
        p.drawLine(QPointF(5, 7.5), QPointF(3, 13.5))
        p.drawLine(QPointF(5, 7.5), QPointF(7, 13.5))
        p.drawArc(QRectF(2.5, 11.5, 5, 4), 180 * 16, 180 * 16)
        p.drawLine(QPointF(19, 7.5), QPointF(17, 13.5))
        p.drawLine(QPointF(19, 7.5), QPointF(21, 13.5))
        p.drawArc(QRectF(16.5, 11.5, 5, 4), 180 * 16, 180 * 16)
    elif name == "grid":
        p.drawRoundedRect(QRectF(3.5, 3.5, 7, 7), 1.6, 1.6)
        p.drawRoundedRect(QRectF(13.5, 3.5, 7, 7), 1.6, 1.6)
        p.drawRoundedRect(QRectF(3.5, 13.5, 7, 7), 1.6, 1.6)
        p.drawRoundedRect(QRectF(13.5, 13.5, 7, 7), 1.6, 1.6)
    elif name == "swap":
        p.drawLine(QPointF(4, 8), QPointF(20, 8))
        p.drawLine(QPointF(16, 4.5), QPointF(20, 8))
        p.drawLine(QPointF(16, 11.5), QPointF(20, 8))
        p.drawLine(QPointF(20, 16), QPointF(4, 16))
        p.drawLine(QPointF(8, 12.5), QPointF(4, 16))
        p.drawLine(QPointF(8, 19.5), QPointF(4, 16))
    elif name == "excel":
        p.drawRoundedRect(QRectF(4.5, 3, 15, 18), 2, 2)
        p.drawLine(QPointF(8, 9), QPointF(16, 9))
        p.drawLine(QPointF(8, 13), QPointF(16, 13))
        p.drawLine(QPointF(8, 17), QPointF(16, 17))
        p.drawLine(QPointF(12, 9), QPointF(12, 17))
    elif name == "megaphone":
        path = QPainterPath()
        path.moveTo(4, 10)
        path.lineTo(9, 10)
        path.lineTo(18, 5.5)
        path.lineTo(18, 18.5)
        path.lineTo(9, 14)
        path.lineTo(4, 14)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(7, 14), QPointF(8.5, 19))
    elif name == "flag":
        p.drawLine(QPointF(5.5, 3.5), QPointF(5.5, 20.5))
        path = QPainterPath()
        path.moveTo(5.5, 4.5)
        path.lineTo(18.5, 4.5)
        path.lineTo(16, 9)
        path.lineTo(18.5, 13.5)
        path.lineTo(5.5, 13.5)
        p.drawPath(path)
    elif name == "trash":
        p.drawLine(QPointF(4.5, 6.5), QPointF(19.5, 6.5))
        p.drawLine(QPointF(9, 6.5), QPointF(9.5, 4))
        p.drawLine(QPointF(9.5, 4), QPointF(14.5, 4))
        p.drawLine(QPointF(14.5, 4), QPointF(15, 6.5))
        p.drawRoundedRect(QRectF(6.5, 6.5, 11, 13.5), 1.5, 1.5)
        p.drawLine(QPointF(10, 10.5), QPointF(10, 16.5))
        p.drawLine(QPointF(14, 10.5), QPointF(14, 16.5))
    elif name == "shield":
        path = QPainterPath()
        path.moveTo(12, 3)
        path.lineTo(19, 6)
        path.lineTo(19, 12.2)
        path.quadTo(19, 17.5, 12, 21)
        path.quadTo(5, 17.5, 5, 12.2)
        path.lineTo(5, 6)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12, 8.5), QPointF(12, 13))
        p.drawPoint(QPointF(12, 16))
    elif name == "panel_left":
        p.drawRoundedRect(QRectF(3.5, 4, 17, 16), 2.2, 2.2)
        p.drawLine(QPointF(9, 4), QPointF(9, 20))
        p.drawLine(QPointF(15.5, 9.5), QPointF(13, 12))
        p.drawLine(QPointF(13, 12), QPointF(15.5, 14.5))
    elif name == "panel_right":
        p.drawRoundedRect(QRectF(3.5, 4, 17, 16), 2.2, 2.2)
        p.drawLine(QPointF(9, 4), QPointF(9, 20))
        p.drawLine(QPointF(13, 9.5), QPointF(15.5, 12))
        p.drawLine(QPointF(15.5, 12), QPointF(13, 14.5))
    elif name == "chevrons":
        p.drawLine(QPointF(8, 9), QPointF(12, 5.5))
        p.drawLine(QPointF(12, 5.5), QPointF(16, 9))
        p.drawLine(QPointF(8, 15), QPointF(12, 18.5))
        p.drawLine(QPointF(12, 18.5), QPointF(16, 15))
    elif name == "refresh":
        p.drawArc(QRectF(4.5, 4.5, 15, 15), 35 * 16, 285 * 16)
        p.drawLine(QPointF(19.5, 5), QPointF(19.5, 9.5))
        p.drawLine(QPointF(15, 9.5), QPointF(19.5, 9.5))
    elif name == "moon":
        path = QPainterPath()
        path.moveTo(15.5, 4.5)
        path.cubicTo(10, 5.5, 7, 10.5, 8.5, 15.5)
        path.cubicTo(10, 19.5, 15, 21, 19.5, 18.5)
        path.cubicTo(14.5, 18.5, 12, 14.5, 12.5, 9.5)
        path.cubicTo(12.8, 7.2, 14, 5.5, 15.5, 4.5)
        p.drawPath(path)
    elif name == "sun":
        p.drawEllipse(QPointF(12, 12), 4, 4)
        for dx, dy in ((0, -8), (0, 8), (-8, 0), (8, 0), (-5.6, -5.6), (5.6, 5.6), (-5.6, 5.6), (5.6, -5.6)):
            p.drawLine(QPointF(12 + dx * 0.72, 12 + dy * 0.72), QPointF(12 + dx, 12 + dy))
    elif name == "info":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawLine(QPointF(12, 11), QPointF(12, 16.5))
        p.drawPoint(QPointF(12, 8))
    elif name == "store":
        p.drawRoundedRect(QRectF(4, 10, 16, 10), 1.5, 1.5)
        p.drawLine(QPointF(3, 10), QPointF(5.5, 4.5))
        p.drawLine(QPointF(5.5, 4.5), QPointF(18.5, 4.5))
        p.drawLine(QPointF(18.5, 4.5), QPointF(21, 10))
        p.drawLine(QPointF(10, 20), QPointF(10, 14.5))
        p.drawLine(QPointF(10, 14.5), QPointF(14, 14.5))
        p.drawLine(QPointF(14, 14.5), QPointF(14, 20))
    elif name == "home":
        path = QPainterPath()
        path.moveTo(4, 11)
        path.lineTo(12, 4)
        path.lineTo(20, 11)
        p.drawPath(path)
        p.drawLine(QPointF(6, 10), QPointF(6, 19.5))
        p.drawLine(QPointF(6, 19.5), QPointF(18, 19.5))
        p.drawLine(QPointF(18, 19.5), QPointF(18, 10))
    elif name == "warehouse":
        path = QPainterPath()
        path.moveTo(3.5, 9.5)
        path.lineTo(12, 4.5)
        path.lineTo(20.5, 9.5)
        path.lineTo(20.5, 19.5)
        path.lineTo(3.5, 19.5)
        path.closeSubpath()
        p.drawPath(path)
        p.drawRect(QRectF(8, 13, 8, 6.5))
        p.drawLine(QPointF(8, 16.2), QPointF(16, 16.2))
    elif name == "database":
        p.drawEllipse(QRectF(5, 4, 14, 4.8))
        p.drawLine(QPointF(5, 6.4), QPointF(5, 17.6))
        p.drawLine(QPointF(19, 6.4), QPointF(19, 17.6))
        p.drawArc(QRectF(5, 10, 14, 4.8), 180 * 16, 180 * 16)
        p.drawArc(QRectF(5, 15.2, 14, 4.8), 180 * 16, 180 * 16)
    elif name == "check":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawLine(QPointF(8.5, 12.2), QPointF(11, 14.8))
        p.drawLine(QPointF(11, 14.8), QPointF(16, 9.2))
    elif name == "undo":
        p.drawLine(QPointF(8, 7), QPointF(4.5, 10.5))
        p.drawLine(QPointF(4.5, 10.5), QPointF(8, 14))
        p.drawLine(QPointF(5, 10.5), QPointF(15, 10.5))
        p.drawArc(QRectF(11, 10.5, 8, 8), 270 * 16, 180 * 16)
        p.drawLine(QPointF(15, 18.5), QPointF(11, 18.5))
    elif name == "chevron_left":
        p.drawLine(QPointF(15, 6), QPointF(9, 12))
        p.drawLine(QPointF(9, 12), QPointF(15, 18))
    elif name == "chevron_right":
        p.drawLine(QPointF(9, 6), QPointF(15, 12))
        p.drawLine(QPointF(15, 12), QPointF(9, 18))
    elif name == "lock":
        p.drawRoundedRect(QRectF(5.5, 11, 13, 9), 2, 2)
        p.drawArc(QRectF(8, 5, 8, 11), 0, 180 * 16)
    elif name == "eye":
        p.drawArc(QRectF(3, 6.5, 18, 11), 0, 180 * 16)
        p.drawArc(QRectF(3, 6.5, 18, 11), 180 * 16, 180 * 16)
        p.drawEllipse(QPointF(12, 12), 2.5, 2.5)
    elif name == "chat":
        path = QPainterPath()
        path.addRoundedRect(QRectF(4, 5, 16, 11.5), 2.5, 2.5)
        p.drawPath(path)
        p.drawLine(QPointF(8, 16.5), QPointF(6.5, 20))
        p.drawLine(QPointF(6.5, 20), QPointF(11.5, 16.5))
    elif name == "filter":
        path = QPainterPath()
        path.moveTo(4, 5.5)
        path.lineTo(20, 5.5)
        path.lineTo(14, 12.5)
        path.lineTo(14, 18.5)
        path.lineTo(10, 16.5)
        path.lineTo(10, 12.5)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "sort_asc":
        p.drawLine(QPointF(7, 18), QPointF(7, 6))
        p.drawLine(QPointF(4.5, 8.5), QPointF(7, 6))
        p.drawLine(QPointF(9.5, 8.5), QPointF(7, 6))
        p.drawLine(QPointF(13, 8), QPointF(19, 8))
        p.drawLine(QPointF(13, 12), QPointF(17.5, 12))
        p.drawLine(QPointF(13, 16), QPointF(15.5, 16))
    elif name == "sort_desc":
        p.drawLine(QPointF(7, 6), QPointF(7, 18))
        p.drawLine(QPointF(4.5, 15.5), QPointF(7, 18))
        p.drawLine(QPointF(9.5, 15.5), QPointF(7, 18))
        p.drawLine(QPointF(13, 8), QPointF(15.5, 8))
        p.drawLine(QPointF(13, 12), QPointF(17.5, 12))
        p.drawLine(QPointF(13, 16), QPointF(19, 16))
    elif name == "search":
        p.drawEllipse(QPointF(10.5, 10.5), 6, 6)
        p.drawLine(QPointF(15.2, 15.2), QPointF(19.5, 19.5))

    p.end()
    return QIcon(pm)
