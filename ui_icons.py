"""
ui_icons.py — Corporate vector icon engine (QPainter) + Windows 10/11 Fusion QPalette helper.
Zero external asset or QtSvg dependencies; crisp on HiDPI; eliminates Windows Dark Mode Qt6 artifacts.
Shared across InverScan (Child) and InverScan Control (Admin).
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QPolygonF,
)


def apply_fusion_palette(app, dark: bool, accent_mode: str = "child") -> None:
    """Force Fusion style + complete QPalette matching Windows 10/11 corporate Light/Dark themes."""
    try:
        app.setStyle("Fusion")
    except Exception:
        pass

    is_admin = str(accent_mode or "").lower() == "admin"
    pal = QPalette()
    if dark:
        bg_window = QColor("#181A1F")
        bg_base = QColor("#1E2128")
        bg_alt = QColor("#22262E")
        bg_btn = QColor("#282C34")
        fg_main = QColor("#E5E7EB")
        fg_muted = QColor("#9CA3AF")
        fg_disabled = QColor("#6B7280")
        accent = QColor("#DC2626") if is_admin else QColor("#0EA5E9")
        tip_bg = QColor("#262A33")
        tip_fg = QColor("#F3F4F6")
    else:
        bg_window = QColor("#F3F4F6")
        bg_base = QColor("#FFFFFF")
        bg_alt = QColor("#F8FAFC")
        bg_btn = QColor("#FFFFFF")
        fg_main = QColor("#111827")
        fg_muted = QColor("#4B5563")
        fg_disabled = QColor("#9CA3AF")
        accent = QColor("#B91C1C") if is_admin else QColor("#0284C7")
        tip_bg = QColor("#111827")
        tip_fg = QColor("#F9FAFB")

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


def make_brand_pixmap(app_kind: str = "child", size: int = 28) -> QPixmap:
    """Render the corporate InverScan / InverScan Control emblem with HiDPI sharpness."""
    is_admin = str(app_kind or "").lower() == "admin"
    dpr = 2
    px = size * dpr
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    s = float(size)

    bg_col = QColor("#16181D") if is_admin else QColor("#0C233A")
    bar_col = QColor("#111318") if is_admin else QColor("#0C233A")
    accent_col = QColor("#DC2626") if is_admin else QColor("#0EA5E9")
    white = QColor("#FFFFFF")

    # Rounded-square corporate badge
    pad = s * 0.03
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(bg_col)
    p.drawRoundedRect(QRectF(pad, pad, s - 2 * pad, s - 2 * pad), s * 0.22, s * 0.22)

    # Viewfinder brackets
    p.setBrush(white)
    bt = max(1.3, s * 0.052)
    bl = s * 0.19
    mx = s * 0.145
    my = s * 0.175
    # Top-left
    p.drawRect(QRectF(mx, my, bl, bt))
    p.drawRect(QRectF(mx, my, bt, bl))
    # Top-right
    p.drawRect(QRectF(s - mx - bl, my, bl, bt))
    p.drawRect(QRectF(s - mx - bt, my, bt, bl))
    # Bottom-left
    p.drawRect(QRectF(mx, s - my - bt, bl, bt))
    p.drawRect(QRectF(mx, s - my - bl, bt, bl))
    # Bottom-right
    p.drawRect(QRectF(s - mx - bl, s - my - bt, bl, bt))
    p.drawRect(QRectF(s - mx - bt, s - my - bl, bt, bl))

    # White barcode target window
    cx0, cy0 = s * 0.175, s * 0.275
    cw, ch = s - 2 * cx0, s - 2 * cy0
    p.drawRoundedRect(QRectF(cx0, cy0, cw, ch), s * 0.05, s * 0.05)

    # High-contrast barcode bars inside target window
    p.setBrush(bar_col)
    for bx0, bx1 in ((0.24, 0.30), (0.34, 0.38), (0.42, 0.50), (0.54, 0.59), (0.63, 0.69), (0.72, 0.76)):
        p.drawRect(QRectF(s * bx0, s * 0.32, s * (bx1 - bx0), s * 0.36))

    # Precision horizontal laser scan beam
    bh = max(1.6, s * 0.055)
    p.setBrush(accent_col)
    p.drawRect(QRectF(s * 0.11, (s - bh) / 2.0, s * 0.78, bh))

    # Admin Danger Red shield in top-right corner
    if is_admin:
        scx, scy = s * 0.84, s * 0.16
        sw, sh = s * 0.14, s * 0.16
        poly = QPolygonF([
            QPointF(scx, scy - sh * 0.50),
            QPointF(scx + sw * 0.50, scy - sh * 0.28),
            QPointF(scx + sw * 0.46, scy + sh * 0.12),
            QPointF(scx + sw * 0.22, scy + sh * 0.36),
            QPointF(scx, scy + sh * 0.52),
            QPointF(scx - sw * 0.22, scy + sh * 0.36),
            QPointF(scx - sw * 0.46, scy + sh * 0.12),
            QPointF(scx - sw * 0.50, scy - sh * 0.28),
        ])
        p.setBrush(accent_col)
        p.drawPolygon(poly)

    p.end()
    return pm


def make_brand_icon(app_kind: str = "child", size: int = 28) -> QIcon:
    return QIcon(make_brand_pixmap(app_kind=app_kind, size=size))


def make_status_dot(color: str = "#16A34A", size: int = 12, ring: bool = False) -> QIcon:
    """Render a crisp anti-aliased corporate status indicator dot (replaces colored circle emojis)."""
    dpr = 2
    px = size * dpr
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    c = QColor(color)
    cx = size / 2.0
    if ring:
        halo = QColor(c)
        halo.setAlpha(55)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cx), size * 0.44, size * 0.44)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    r = size * (0.28 if ring else 0.34)
    p.drawEllipse(QPointF(cx, cx), r, r)
    p.end()
    return QIcon(pm)


def make_icon(name: str, color: str = "#475569", size: int = 16) -> QIcon:
    """Render a crisp anti-aliased monochrome corporate vector icon on a 24x24 coordinate grid."""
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
    elif name == "shield_lock":
        path = QPainterPath()
        path.moveTo(12, 3)
        path.lineTo(19.2, 6)
        path.lineTo(19.2, 12.2)
        path.quadTo(19.2, 17.6, 12, 21)
        path.quadTo(4.8, 17.6, 4.8, 12.2)
        path.lineTo(4.8, 6)
        path.closeSubpath()
        p.drawPath(path)
        p.drawRoundedRect(QRectF(9.0, 11.4, 6.0, 4.8), 1.0, 1.0)
        p.drawArc(QRectF(10.1, 8.6, 3.8, 4.2), 0, 180 * 16)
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
    elif name in ("check", "check_circle"):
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
    elif name == "arrow_right":
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
        p.drawLine(QPointF(13.5, 6.5), QPointF(19, 12))
        p.drawLine(QPointF(13.5, 17.5), QPointF(19, 12))
    elif name == "play":
        poly = QPolygonF([QPointF(7.5, 5.5), QPointF(18.5, 12), QPointF(7.5, 18.5)])
        p.setBrush(col)
        p.drawPolygon(poly)
    elif name == "x_close":
        p.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5))
        p.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))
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
    elif name == "folder_open":
        path = QPainterPath()
        path.moveTo(3.5, 7.5)
        path.lineTo(3.5, 18.5)
        path.lineTo(20.5, 18.5)
        path.lineTo(20.5, 9.5)
        path.lineTo(11.5, 9.5)
        path.lineTo(9.5, 6.5)
        path.lineTo(4.5, 6.5)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "bar_chart":
        p.drawLine(QPointF(4, 19.5), QPointF(20, 19.5))
        p.drawRect(QRectF(5.5, 12, 3.2, 7.5))
        p.drawRect(QRectF(10.4, 6.5, 3.2, 13.0))
        p.drawRect(QRectF(15.3, 9.5, 3.2, 10.0))
    elif name == "download":
        p.drawLine(QPointF(12, 4.5), QPointF(12, 15))
        p.drawLine(QPointF(8.2, 11.2), QPointF(12, 15))
        p.drawLine(QPointF(15.8, 11.2), QPointF(12, 15))
        p.drawLine(QPointF(5, 19), QPointF(19, 19))
    elif name == "coins":
        p.drawEllipse(QRectF(4.5, 5.5, 11, 4.4))
        p.drawLine(QPointF(4.5, 7.7), QPointF(4.5, 16.5))
        p.drawLine(QPointF(15.5, 7.7), QPointF(15.5, 16.5))
        p.drawArc(QRectF(4.5, 10.0, 11, 4.4), 180 * 16, 180 * 16)
        p.drawArc(QRectF(4.5, 14.3, 11, 4.4), 180 * 16, 180 * 16)
        p.drawArc(QRectF(12.5, 10.5, 7.5, 7.5), -90 * 16, 180 * 16)
    elif name == "map_pin":
        path = QPainterPath()
        path.moveTo(12, 20.5)
        path.cubicTo(6.5, 15.2, 5.5, 12.2, 5.5, 9.5)
        path.arcTo(QRectF(5.5, 3.5, 13, 12), 180, -180)
        path.cubicTo(18.5, 12.2, 17.5, 15.2, 12, 20.5)
        p.drawPath(path)
        p.drawEllipse(QPointF(12, 9.5), 2.2, 2.2)
    elif name == "alert_triangle":
        path = QPainterPath()
        path.moveTo(12, 4)
        path.lineTo(20.5, 19)
        path.lineTo(3.5, 19)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12, 9.5), QPointF(12, 13.8))
        p.drawPoint(QPointF(12, 16.4))
    elif name == "user":
        p.drawEllipse(QPointF(12, 8), 3.6, 3.6)
        p.drawArc(QRectF(5, 14, 14, 11), 0, 180 * 16)
    elif name == "clock":
        p.drawEllipse(QPointF(12, 12), 8.2, 8.2)
        p.drawLine(QPointF(12, 7.5), QPointF(12, 12))
        p.drawLine(QPointF(12, 12), QPointF(15.5, 14))
    elif name == "barcode":
        for bx in (4.5, 8.0, 10.5, 14.0, 16.5, 19.5):
            p.drawLine(QPointF(bx, 6), QPointF(bx, 18))
    elif name == "dept_fmcg":
        # Crisp corporate shopping basket for FMCG
        p.drawLine(QPointF(4, 10), QPointF(20, 10))
        p.drawLine(QPointF(5.5, 10), QPointF(7.2, 18.5))
        p.drawLine(QPointF(7.2, 18.5), QPointF(16.8, 18.5))
        p.drawLine(QPointF(16.8, 18.5), QPointF(18.5, 10))
        p.drawLine(QPointF(8.5, 10), QPointF(10.5, 5.5))
        p.drawLine(QPointF(15.5, 10), QPointF(13.5, 5.5))
        p.drawLine(QPointF(10, 13), QPointF(10, 16))
        p.drawLine(QPointF(14, 13), QPointF(14, 16))
    elif name == "dept_toys":
        # Crisp corporate 3D cube / stationery box for Toys & Stationery
        path = QPainterPath()
        path.moveTo(12, 4)
        path.lineTo(19.5, 8)
        path.lineTo(19.5, 16)
        path.lineTo(12, 20)
        path.lineTo(4.5, 16)
        path.lineTo(4.5, 8)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(4.5, 8), QPointF(12, 12))
        p.drawLine(QPointF(19.5, 8), QPointF(12, 12))
        p.drawLine(QPointF(12, 12), QPointF(12, 20))
    elif name == "dept_apparel":
        # Crisp corporate apparel tag for Clothing & Footwear
        path = QPainterPath()
        path.moveTo(4.5, 11.5)
        path.lineTo(12, 4)
        path.lineTo(19.5, 4)
        path.lineTo(19.5, 11.5)
        path.lineTo(12, 19)
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(col)
        p.drawEllipse(QPointF(16, 7.5), 1.3, 1.3)
    elif name == "dept_all":
        # Crisp stacked layers for All Departments
        path = QPainterPath()
        path.moveTo(12, 4.5)
        path.lineTo(20, 8.8)
        path.lineTo(12, 13.1)
        path.lineTo(4, 8.8)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(4, 12.6), QPointF(12, 16.8))
        p.drawLine(QPointF(12, 16.8), QPointF(20, 12.6))
        p.drawLine(QPointF(4, 16.0), QPointF(12, 20.2))
        p.drawLine(QPointF(12, 20.2), QPointF(20, 16.0))

    p.end()
    return QIcon(pm)
