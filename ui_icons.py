"""
ui_icons.py — REVIS Corporate Vector Icon Engine (QPainter, 3x HiDPI) + Fusion QPalette.
Exact symmetrical 24x24 minimalist geometry, zero external asset/QtSvg dependencies.
Shared across REVIS (Child) and REVIS Control (Admin).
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

# Exact normalized 0..1 polygons for the REVIS 3rd-variant V-visor origami owl logo
_OWL_FOREHEAD = ((0.320, 0.225), (0.680, 0.225), (0.500, 0.430))
_OWL_EAR_L = ((0.115, 0.095), (0.285, 0.235), (0.415, 0.405), (0.175, 0.305))
_OWL_EAR_R = tuple((1.0 - x, y) for x, y in _OWL_EAR_L)
_OWL_VISOR = (
    (0.050, 0.285),
    (0.500, 0.470),
    (0.950, 0.285),
    (0.875, 0.400),
    (0.500, 0.610),
    (0.125, 0.400),
)
_OWL_CHEEK_L = (
    (0.145, 0.455),
    (0.225, 0.500),
    (0.265, 0.640),
    (0.395, 0.595),
    (0.440, 0.625),
    (0.375, 0.740),
    (0.445, 0.860),
    (0.215, 0.770),
    (0.095, 0.615),
)
_OWL_CHEEK_R = tuple((1.0 - x, y) for x, y in _OWL_CHEEK_L)
_OWL_BEAK = ((0.500, 0.645), (0.590, 0.745), (0.500, 0.915), (0.410, 0.745))


def _draw_revis_owl(
    painter: QPainter,
    box_x: float,
    box_y: float,
    box_size: float,
    body_col: QColor,
    visor_col: QColor,
) -> None:
    """Paint the symmetrical REVIS V-visor origami owl inside the given square box."""
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)

    def _poly(pts) -> QPolygonF:
        return QPolygonF([QPointF(box_x + x * box_size, box_y + y * box_size) for x, y in pts])

    painter.setBrush(body_col)
    for pts in (_OWL_FOREHEAD, _OWL_EAR_L, _OWL_EAR_R, _OWL_CHEEK_L, _OWL_CHEEK_R, _OWL_BEAK):
        painter.drawPolygon(_poly(pts))
    painter.setBrush(visor_col)
    painter.drawPolygon(_poly(_OWL_VISOR))
    painter.restore()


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


def make_brand_pixmap(app_kind: str = "child", size: int = 28, dark: bool = False) -> QPixmap:
    """Render the REVIS / REVIS Control origami owl-visor emblem cleanly for Light & Dark UI."""
    is_admin = str(app_kind or "").lower() == "admin"
    dpr = 3
    px = size * dpr
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if dark:
        body_col = QColor("#E2E8F0")
        visor_col = QColor("#EF4444") if is_admin else QColor("#38BDF8")
    else:
        body_col = QColor("#16181D") if is_admin else QColor("#0C233A")
        visor_col = QColor("#DC2626") if is_admin else QColor("#0EA5E9")

    pad = size * 0.04
    _draw_revis_owl(p, pad, pad, size - 2.0 * pad, body_col, visor_col)
    p.end()
    return pm


def make_brand_icon(app_kind: str = "child", size: int = 28, dark: bool = False) -> QIcon:
    return QIcon(make_brand_pixmap(app_kind=app_kind, size=size, dark=dark))


def make_status_dot(color: str = "#16A34A", size: int = 12, ring: bool = False) -> QIcon:
    """Render a crisp anti-aliased corporate status indicator dot."""
    dpr = 3
    px = size * dpr
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    c = QColor(color)
    cx = size / 2.0
    p.setPen(Qt.PenStyle.NoPen)
    if ring:
        halo = QColor(c)
        halo.setAlpha(55)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cx), size * 0.44, size * 0.44)
    p.setBrush(c)
    r = size * (0.27 if ring else 0.33)
    p.drawEllipse(QPointF(cx, cx), r, r)
    p.end()
    return QIcon(pm)


def make_icon(name: str, color: str = "#475569", size: int = 18) -> QIcon:
    """Render a symmetrical Lucide-style minimalist monochrome vector icon on a 24x24 grid."""
    dpr = 3
    px = size * dpr
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    scale = size / 24.0
    p.scale(scale, scale)

    col = QColor(color)
    pen = QPen(col, 1.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "revis_owl":
        # Monochrome minimalist icon version of the REVIS 3rd-variant owl logo (for Admin Sverka nav)
        _draw_revis_owl(p, 1.5, 1.5, 21.0, col, col)

    elif name == "radio":
        # True horizontal left/right broadcast waves + centered pulse dot
        p.setBrush(col)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(12, 12), 2.2, 2.2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen)
        # Inner symmetric left & right arcs
        p.drawArc(QRectF(7.2, 7.2, 9.6, 9.6), -42 * 16, 84 * 16)
        p.drawArc(QRectF(7.2, 7.2, 9.6, 9.6), 138 * 16, 84 * 16)
        # Outer symmetric left & right arcs
        p.drawArc(QRectF(3.2, 3.2, 17.6, 17.6), -42 * 16, 84 * 16)
        p.drawArc(QRectF(3.2, 3.2, 17.6, 17.6), 138 * 16, 84 * 16)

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
        # Clean symmetric 2x2 minimalist grid
        p.drawRoundedRect(QRectF(3.5, 3.5, 7.0, 7.0), 1.6, 1.6)
        p.drawRoundedRect(QRectF(13.5, 3.5, 7.0, 7.0), 1.6, 1.6)
        p.drawRoundedRect(QRectF(3.5, 13.5, 7.0, 7.0), 1.6, 1.6)
        p.drawRoundedRect(QRectF(13.5, 13.5, 7.0, 7.0), 1.6, 1.6)

    elif name == "swap":
        p.drawLine(QPointF(4, 8), QPointF(20, 8))
        p.drawLine(QPointF(16.5, 4.5), QPointF(20, 8))
        p.drawLine(QPointF(16.5, 11.5), QPointF(20, 8))
        p.drawLine(QPointF(20, 16), QPointF(4, 16))
        p.drawLine(QPointF(7.5, 12.5), QPointF(4, 16))
        p.drawLine(QPointF(7.5, 19.5), QPointF(4, 16))

    elif name == "excel":
        # Clean minimalist table-sheet icon (symmetric columns & header)
        p.drawRoundedRect(QRectF(3.5, 3.5, 17.0, 17.0), 2.2, 2.2)
        p.drawLine(QPointF(3.5, 9.0), QPointF(20.5, 9.0))
        p.drawLine(QPointF(3.5, 14.5), QPointF(20.5, 14.5))
        p.drawLine(QPointF(9.5, 9.0), QPointF(9.5, 20.5))

    elif name == "megaphone":
        # Clean minimalist broadcast chat / message icon (symmetrical & crisp)
        path = QPainterPath()
        path.moveTo(4.0, 9.5)
        path.lineTo(9.5, 9.5)
        path.lineTo(18.5, 5.0)
        path.lineTo(18.5, 19.0)
        path.lineTo(9.5, 14.5)
        path.lineTo(4.0, 14.5)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(7.0, 14.5), QPointF(7.0, 19.0))

    elif name == "flag":
        # Crisp minimalist pennant flag
        p.drawLine(QPointF(5.5, 3.5), QPointF(5.5, 20.5))
        path = QPainterPath()
        path.moveTo(5.5, 4.5)
        path.lineTo(19.0, 4.5)
        path.lineTo(16.5, 9.0)
        path.lineTo(19.0, 13.5)
        path.lineTo(5.5, 13.5)
        p.drawPath(path)

    elif name == "trash":
        # Exact Lucide trash-2
        p.drawLine(QPointF(4.0, 6.5), QPointF(20.0, 6.5))
        p.drawLine(QPointF(9.0, 6.5), QPointF(9.0, 4.2))
        p.drawLine(QPointF(9.0, 4.2), QPointF(15.0, 4.2))
        p.drawLine(QPointF(15.0, 4.2), QPointF(15.0, 6.5))
        p.drawRoundedRect(QRectF(6.0, 6.5, 12.0, 13.5), 1.8, 1.8)
        p.drawLine(QPointF(10.0, 10.5), QPointF(10.0, 16.5))
        p.drawLine(QPointF(14.0, 10.5), QPointF(14.0, 16.5))

    elif name == "shield":
        path = QPainterPath()
        path.moveTo(12, 3.2)
        path.lineTo(19, 6.0)
        path.lineTo(19, 12.0)
        path.quadTo(19, 17.6, 12, 20.8)
        path.quadTo(5, 17.6, 5, 12.0)
        path.lineTo(5, 6.0)
        path.closeSubpath()
        p.drawPath(path)

    elif name == "shield_lock":
        path = QPainterPath()
        path.moveTo(12, 3.0)
        path.lineTo(19.2, 5.8)
        path.lineTo(19.2, 12.0)
        path.quadTo(19.2, 17.6, 12, 21.0)
        path.quadTo(4.8, 17.6, 4.8, 12.0)
        path.lineTo(4.8, 5.8)
        path.closeSubpath()
        p.drawPath(path)
        p.drawRoundedRect(QRectF(9.0, 11.4, 6.0, 4.8), 1.0, 1.0)
        p.drawArc(QRectF(10.1, 8.6, 3.8, 4.2), 0, 180 * 16)

    elif name == "panel_left":
        p.drawRoundedRect(QRectF(3.5, 4.0, 17.0, 16.0), 2.2, 2.2)
        p.drawLine(QPointF(9.0, 4.0), QPointF(9.0, 20.0))
        p.drawLine(QPointF(15.5, 9.5), QPointF(13.0, 12.0))
        p.drawLine(QPointF(13.0, 12.0), QPointF(15.5, 14.5))

    elif name == "panel_right":
        p.drawRoundedRect(QRectF(3.5, 4.0, 17.0, 16.0), 2.2, 2.2)
        p.drawLine(QPointF(9.0, 4.0), QPointF(9.0, 20.0))
        p.drawLine(QPointF(13.0, 9.5), QPointF(15.5, 12.0))
        p.drawLine(QPointF(15.5, 12.0), QPointF(13.0, 14.5))

    elif name == "refresh":
        # Ultra-clean symmetrical circular refresh arrow
        p.drawArc(QRectF(4.2, 4.2, 15.6, 15.6), 42 * 16, 285 * 16)
        p.drawLine(QPointF(19.5, 4.5), QPointF(19.5, 9.2))
        p.drawLine(QPointF(14.8, 9.2), QPointF(19.5, 9.2))

    elif name == "moon":
        path = QPainterPath()
        path.moveTo(15.8, 4.5)
        path.cubicTo(10.2, 5.2, 6.8, 10.2, 8.2, 15.2)
        path.cubicTo(9.6, 19.6, 14.8, 21.0, 19.5, 18.4)
        path.cubicTo(14.6, 18.4, 12.0, 14.4, 12.6, 9.4)
        path.cubicTo(13.0, 7.2, 14.2, 5.4, 15.8, 4.5)
        p.drawPath(path)

    elif name == "sun":
        p.drawEllipse(QPointF(12, 12), 4.0, 4.0)
        for dx, dy in (
            (0, -8.2), (0, 8.2), (-8.2, 0), (8.2, 0),
            (-5.8, -5.8), (5.8, 5.8), (-5.8, 5.8), (5.8, -5.8),
        ):
            p.drawLine(QPointF(12 + dx * 0.72, 12 + dy * 0.72), QPointF(12 + dx, 12 + dy))

    elif name == "info":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawLine(QPointF(12, 11.2), QPointF(12, 16.4))
        p.setBrush(col)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(12, 8.0), 1.05, 1.05)

    elif name == "store":
        # Clean minimalist symmetrical retail branch building
        p.drawRoundedRect(QRectF(4.0, 9.5, 16.0, 10.5), 1.6, 1.6)
        p.drawLine(QPointF(3.2, 9.5), QPointF(5.5, 4.5))
        p.drawLine(QPointF(5.5, 4.5), QPointF(18.5, 4.5))
        p.drawLine(QPointF(18.5, 4.5), QPointF(20.8, 9.5))
        p.drawLine(QPointF(9.5, 20.0), QPointF(9.5, 14.2))
        p.drawLine(QPointF(9.5, 14.2), QPointF(14.5, 14.2))
        p.drawLine(QPointF(14.5, 14.2), QPointF(14.5, 20.0))

    elif name == "home":
        # Symmetrical Lucide home
        path = QPainterPath()
        path.moveTo(3.5, 10.8)
        path.lineTo(12.0, 3.8)
        path.lineTo(20.5, 10.8)
        p.drawPath(path)
        p.drawLine(QPointF(5.5, 9.5), QPointF(5.5, 19.8))
        p.drawLine(QPointF(5.5, 19.8), QPointF(18.5, 19.8))
        p.drawLine(QPointF(18.5, 19.8), QPointF(18.5, 9.5))
        p.drawLine(QPointF(9.8, 19.8), QPointF(9.8, 14.2))
        p.drawLine(QPointF(9.8, 14.2), QPointF(14.2, 14.2))
        p.drawLine(QPointF(14.2, 14.2), QPointF(14.2, 19.8))

    elif name == "warehouse":
        # Symmetrical Lucide warehouse
        path = QPainterPath()
        path.moveTo(3.5, 9.2)
        path.lineTo(12.0, 4.2)
        path.lineTo(20.5, 9.2)
        path.lineTo(20.5, 19.8)
        path.lineTo(3.5, 19.8)
        path.closeSubpath()
        p.drawPath(path)
        p.drawRect(QRectF(7.8, 12.8, 8.4, 7.0))
        p.drawLine(QPointF(7.8, 16.3), QPointF(16.2, 16.3))

    elif name == "database":
        # Exact symmetrical Lucide database cylinder
        p.drawEllipse(QRectF(4.8, 3.8, 14.4, 4.4))
        p.drawLine(QPointF(4.8, 6.0), QPointF(4.8, 18.0))
        p.drawLine(QPointF(19.2, 6.0), QPointF(19.2, 18.0))
        p.drawArc(QRectF(4.8, 9.8, 14.4, 4.4), 180 * 16, 180 * 16)
        p.drawArc(QRectF(4.8, 15.8, 14.4, 4.4), 180 * 16, 180 * 16)

    elif name in ("check", "check_circle"):
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawLine(QPointF(8.4, 12.2), QPointF(10.9, 14.8))
        p.drawLine(QPointF(10.9, 14.8), QPointF(15.8, 9.4))

    elif name == "undo":
        # Clean symmetrical curved undo arrow
        p.drawLine(QPointF(8.2, 5.8), QPointF(4.8, 9.2))
        p.drawLine(QPointF(4.8, 9.2), QPointF(8.2, 12.6))
        p.drawLine(QPointF(5.2, 9.2), QPointF(14.5, 9.2))
        p.drawArc(QRectF(10.2, 9.2, 8.8, 8.8), 90 * 16, -180 * 16)
        p.drawLine(QPointF(14.6, 18.0), QPointF(9.0, 18.0))

    elif name == "chevron_left":
        p.drawLine(QPointF(14.5, 6.2), QPointF(8.8, 12.0))
        p.drawLine(QPointF(8.8, 12.0), QPointF(14.5, 17.8))

    elif name == "chevron_right":
        p.drawLine(QPointF(9.5, 6.2), QPointF(15.2, 12.0))
        p.drawLine(QPointF(15.2, 12.0), QPointF(9.5, 17.8))

    elif name == "arrow_right":
        p.drawLine(QPointF(5.0, 12.0), QPointF(19.0, 12.0))
        p.drawLine(QPointF(13.5, 6.5), QPointF(19.0, 12.0))
        p.drawLine(QPointF(13.5, 17.5), QPointF(19.0, 12.0))

    elif name == "play":
        poly = QPolygonF([QPointF(7.5, 5.5), QPointF(18.5, 12.0), QPointF(7.5, 18.5)])
        p.setBrush(col)
        p.drawPolygon(poly)

    elif name == "x_close":
        p.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5))
        p.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))

    elif name == "lock":
        p.drawRoundedRect(QRectF(5.5, 11.0, 13.0, 9.0), 2.0, 2.0)
        p.drawArc(QRectF(8.0, 5.0, 8.0, 11.0), 0, 180 * 16)

    elif name == "eye":
        p.drawArc(QRectF(3.0, 6.5, 18.0, 11.0), 0, 180 * 16)
        p.drawArc(QRectF(3.0, 6.5, 18.0, 11.0), 180 * 16, 180 * 16)
        p.drawEllipse(QPointF(12.0, 12.0), 2.4, 2.4)

    elif name == "chat":
        path = QPainterPath()
        path.addRoundedRect(QRectF(4.0, 5.0, 16.0, 11.5), 2.5, 2.5)
        p.drawPath(path)
        p.drawLine(QPointF(8.0, 16.5), QPointF(6.5, 20.0))
        p.drawLine(QPointF(6.5, 20.0), QPointF(11.5, 16.5))

    elif name == "filter":
        path = QPainterPath()
        path.moveTo(4.0, 5.5)
        path.lineTo(20.0, 5.5)
        path.lineTo(14.0, 12.5)
        path.lineTo(14.0, 18.5)
        path.lineTo(10.0, 16.5)
        path.lineTo(10.0, 12.5)
        path.closeSubpath()
        p.drawPath(path)

    elif name == "sort_asc":
        p.drawLine(QPointF(7.0, 18.0), QPointF(7.0, 6.0))
        p.drawLine(QPointF(4.5, 8.5), QPointF(7.0, 6.0))
        p.drawLine(QPointF(9.5, 8.5), QPointF(7.0, 6.0))
        p.drawLine(QPointF(13.0, 8.0), QPointF(19.0, 8.0))
        p.drawLine(QPointF(13.0, 12.0), QPointF(17.5, 12.0))
        p.drawLine(QPointF(13.0, 16.0), QPointF(15.5, 16.0))

    elif name == "sort_desc":
        p.drawLine(QPointF(7.0, 6.0), QPointF(7.0, 18.0))
        p.drawLine(QPointF(4.5, 15.5), QPointF(7.0, 18.0))
        p.drawLine(QPointF(9.5, 15.5), QPointF(7.0, 18.0))
        p.drawLine(QPointF(13.0, 8.0), QPointF(15.5, 8.0))
        p.drawLine(QPointF(13.0, 12.0), QPointF(17.5, 12.0))
        p.drawLine(QPointF(13.0, 16.0), QPointF(19.0, 16.0))

    elif name == "search":
        p.drawEllipse(QPointF(10.5, 10.5), 6.0, 6.0)
        p.drawLine(QPointF(15.2, 15.2), QPointF(19.5, 19.5))

    elif name == "folder_open":
        path = QPainterPath()
        path.moveTo(3.5, 7.2)
        path.lineTo(3.5, 18.5)
        path.lineTo(20.5, 18.5)
        path.lineTo(20.5, 9.2)
        path.lineTo(11.5, 9.2)
        path.lineTo(9.5, 6.2)
        path.lineTo(4.5, 6.2)
        path.closeSubpath()
        p.drawPath(path)

    elif name == "bar_chart":
        p.drawLine(QPointF(4.0, 19.5), QPointF(20.0, 19.5))
        p.drawRect(QRectF(5.5, 12.0, 3.2, 7.5))
        p.drawRect(QRectF(10.4, 6.5, 3.2, 13.0))
        p.drawRect(QRectF(15.3, 9.5, 3.2, 10.0))

    elif name == "download":
        p.drawLine(QPointF(12.0, 4.5), QPointF(12.0, 15.0))
        p.drawLine(QPointF(8.2, 11.2), QPointF(12.0, 15.0))
        p.drawLine(QPointF(15.8, 11.2), QPointF(12.0, 15.0))
        p.drawLine(QPointF(5.0, 19.0), QPointF(19.0, 19.0))

    elif name == "coins":
        p.drawEllipse(QRectF(4.5, 5.5, 11.0, 4.4))
        p.drawLine(QPointF(4.5, 7.7), QPointF(4.5, 16.5))
        p.drawLine(QPointF(15.5, 7.7), QPointF(15.5, 16.5))
        p.drawArc(QRectF(4.5, 10.0, 11.0, 4.4), 180 * 16, 180 * 16)
        p.drawArc(QRectF(4.5, 14.3, 11.0, 4.4), 180 * 16, 180 * 16)

    elif name == "map_pin":
        path = QPainterPath()
        path.moveTo(12.0, 20.5)
        path.cubicTo(6.5, 15.2, 5.5, 12.2, 5.5, 9.5)
        path.arcTo(QRectF(5.5, 3.5, 13.0, 12.0), 180, -180)
        path.cubicTo(18.5, 12.2, 17.5, 15.2, 12.0, 20.5)
        p.drawPath(path)
        p.drawEllipse(QPointF(12.0, 9.5), 2.2, 2.2)

    elif name == "alert_triangle":
        path = QPainterPath()
        path.moveTo(12.0, 4.0)
        path.lineTo(20.5, 19.0)
        path.lineTo(3.5, 19.0)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12.0, 9.5), QPointF(12.0, 13.8))
        p.setBrush(col)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(12.0, 16.4), 1.0, 1.0)

    elif name == "wifi_off":
        # Clean minimalist offline network icon
        p.drawArc(QRectF(3.5, 6.5, 17.0, 14.0), 42 * 16, 96 * 16)
        p.drawArc(QRectF(7.2, 10.2, 9.6, 8.8), 42 * 16, 96 * 16)
        p.setBrush(col)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(12.0, 18.0), 1.3, 1.3)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen)
        p.drawLine(QPointF(4.2, 4.2), QPointF(19.8, 19.8))

    elif name == "user":
        p.drawEllipse(QPointF(12.0, 8.0), 3.6, 3.6)
        p.drawArc(QRectF(5.0, 14.0, 14.0, 11.0), 0, 180 * 16)

    elif name == "clock":
        p.drawEllipse(QPointF(12.0, 12.0), 8.2, 8.2)
        p.drawLine(QPointF(12.0, 7.5), QPointF(12.0, 12.0))
        p.drawLine(QPointF(12.0, 12.0), QPointF(15.5, 14.0))

    p.end()
    return QIcon(pm)
