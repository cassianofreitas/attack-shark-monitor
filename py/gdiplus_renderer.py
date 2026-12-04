from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Optional, Tuple

from .hid_battery_reader import DeviceBatteryStatus
from .led_alert_controller import KeyboardLedAlertController

_gdiplus = ctypes.WinDLL("gdiplus", use_last_error=True)

PIXEL_FORMAT_32BPP_ARGB = 0x0026200A
PIXEL_FORMAT_32BPP_PARGB = 0x000E200B

SMOOTHING_MODE_ANTI_ALIAS = 4
PIXEL_OFFSET_MODE_HIGH_QUALITY = 2
TEXT_RENDERING_HINT_ANTI_ALIAS_GRID_FIT = 3

FILL_MODE_ALTERNATE = 0
UNIT_PIXEL = 2
LINE_CAP_ROUND = 2
LINE_JOIN_ROUND = 2
COMBINE_MODE_REPLACE = 0

FONT_STYLE_BOLD = 1
STRING_FORMAT_FLAGS_NO_WRAP = 0x00001000
STRING_ALIGNMENT_CENTER = 1
STRING_ALIGNMENT_FAR = 2


class _GdiplusStartupInput(ctypes.Structure):
    _fields_ = [
        ("GdiplusVersion", wintypes.UINT),
        ("DebugEventCallback", ctypes.c_void_p),
        ("SuppressBackgroundThread", wintypes.BOOL),
        ("SuppressExternalCodecs", wintypes.BOOL),
    ]


class _RectF(ctypes.Structure):
    _fields_ = [
        ("X", ctypes.c_float),
        ("Y", ctypes.c_float),
        ("Width", ctypes.c_float),
        ("Height", ctypes.c_float),
    ]


_gdiplus.GdiplusStartup.argtypes = [
    ctypes.POINTER(ctypes.c_void_p),
    ctypes.POINTER(_GdiplusStartupInput),
    ctypes.c_void_p,
]
_gdiplus.GdiplusStartup.restype = ctypes.c_int

_gdiplus.GdiplusShutdown.argtypes = [ctypes.c_void_p]
_gdiplus.GdiplusShutdown.restype = None

_gdiplus.GdipCreateBitmapFromScan0.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_void_p),
]
_gdiplus.GdipCreateBitmapFromScan0.restype = ctypes.c_int

_gdiplus.GdipGetImageGraphicsContext.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
_gdiplus.GdipGetImageGraphicsContext.restype = ctypes.c_int

_gdiplus.GdipDeleteGraphics.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDeleteGraphics.restype = ctypes.c_int

_gdiplus.GdipDisposeImage.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDisposeImage.restype = ctypes.c_int

_gdiplus.GdipGraphicsClear.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
_gdiplus.GdipGraphicsClear.restype = ctypes.c_int

_gdiplus.GdipSetSmoothingMode.argtypes = [ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetSmoothingMode.restype = ctypes.c_int

_gdiplus.GdipSetPixelOffsetMode.argtypes = [ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetPixelOffsetMode.restype = ctypes.c_int

_gdiplus.GdipSetTextRenderingHint.argtypes = [ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetTextRenderingHint.restype = ctypes.c_int

_gdiplus.GdipCreatePath.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
_gdiplus.GdipCreatePath.restype = ctypes.c_int

_gdiplus.GdipDeletePath.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDeletePath.restype = ctypes.c_int

_gdiplus.GdipAddPathArc.argtypes = [
    ctypes.c_void_p,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
]
_gdiplus.GdipAddPathArc.restype = ctypes.c_int

_gdiplus.GdipAddPathRectangle.argtypes = [
    ctypes.c_void_p,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
]
_gdiplus.GdipAddPathRectangle.restype = ctypes.c_int

_gdiplus.GdipClosePathFigure.argtypes = [ctypes.c_void_p]
_gdiplus.GdipClosePathFigure.restype = ctypes.c_int

_gdiplus.GdipCreateSolidFill.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
_gdiplus.GdipCreateSolidFill.restype = ctypes.c_int

_gdiplus.GdipDeleteBrush.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDeleteBrush.restype = ctypes.c_int

_gdiplus.GdipCreatePen1.argtypes = [
    ctypes.c_uint32,
    ctypes.c_float,
    ctypes.c_int,
    ctypes.POINTER(ctypes.c_void_p),
]
_gdiplus.GdipCreatePen1.restype = ctypes.c_int

_gdiplus.GdipSetPenStartCap.argtypes = [ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetPenStartCap.restype = ctypes.c_int

_gdiplus.GdipSetPenEndCap.argtypes = [ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetPenEndCap.restype = ctypes.c_int

_gdiplus.GdipSetPenLineJoin.argtypes = [ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetPenLineJoin.restype = ctypes.c_int

_gdiplus.GdipDeletePen.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDeletePen.restype = ctypes.c_int

_gdiplus.GdipFillPath.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
_gdiplus.GdipFillPath.restype = ctypes.c_int

_gdiplus.GdipDrawPath.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
_gdiplus.GdipDrawPath.restype = ctypes.c_int

_gdiplus.GdipFillRectangle.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
]
_gdiplus.GdipFillRectangle.restype = ctypes.c_int

_gdiplus.GdipFillEllipse.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
]
_gdiplus.GdipFillEllipse.restype = ctypes.c_int

_gdiplus.GdipDrawLine.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
    ctypes.c_float,
]
_gdiplus.GdipDrawLine.restype = ctypes.c_int

_gdiplus.GdipSaveGraphics.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
_gdiplus.GdipSaveGraphics.restype = ctypes.c_int

_gdiplus.GdipRestoreGraphics.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
_gdiplus.GdipRestoreGraphics.restype = ctypes.c_int

_gdiplus.GdipSetClipPath.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetClipPath.restype = ctypes.c_int

_gdiplus.GdipCreateFontFamilyFromName.argtypes = [
    wintypes.LPCWSTR,
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_void_p),
]
_gdiplus.GdipCreateFontFamilyFromName.restype = ctypes.c_int

_gdiplus.GdipDeleteFontFamily.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDeleteFontFamily.restype = ctypes.c_int

_gdiplus.GdipCreateFont.argtypes = [
    ctypes.c_void_p,
    ctypes.c_float,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.POINTER(ctypes.c_void_p),
]
_gdiplus.GdipCreateFont.restype = ctypes.c_int

_gdiplus.GdipDeleteFont.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDeleteFont.restype = ctypes.c_int

_gdiplus.GdipCreateStringFormat.argtypes = [
    ctypes.c_int,
    wintypes.LANGID,
    ctypes.POINTER(ctypes.c_void_p),
]
_gdiplus.GdipCreateStringFormat.restype = ctypes.c_int

_gdiplus.GdipDeleteStringFormat.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDeleteStringFormat.restype = ctypes.c_int

_gdiplus.GdipSetStringFormatAlign.argtypes = [ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetStringFormatAlign.restype = ctypes.c_int

_gdiplus.GdipSetStringFormatLineAlign.argtypes = [ctypes.c_void_p, ctypes.c_int]
_gdiplus.GdipSetStringFormatLineAlign.restype = ctypes.c_int

_gdiplus.GdipDrawString.argtypes = [
    ctypes.c_void_p,
    wintypes.LPCWSTR,
    ctypes.c_int,
    ctypes.c_void_p,
    ctypes.POINTER(_RectF),
    ctypes.c_void_p,
    ctypes.c_void_p,
]
_gdiplus.GdipDrawString.restype = ctypes.c_int

_gdiplus.GdipCreateHBITMAPFromBitmap.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(wintypes.HBITMAP),
    ctypes.c_uint32,
]
_gdiplus.GdipCreateHBITMAPFromBitmap.restype = ctypes.c_int

_gdiplus.GdipCreateHICONFromBitmap.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(wintypes.HICON),
]
_gdiplus.GdipCreateHICONFromBitmap.restype = ctypes.c_int


def argb(a: int, r: int, g: int, b: int) -> int:
    return ((a & 0xFF) << 24) | ((r & 0xFF) << 16) | ((g & 0xFF) << 8) | (b & 0xFF)


def get_bar_color(percent: int, is_live: bool, normal_rgb: Tuple[int, int, int], is_dark_mode: bool) -> int:
    if not is_live:
        return argb(180, 107, 114, 128)
    if percent >= 30:
        nr, ng, nb = normal_rgb
        if not is_dark_mode:
            luminance = 0.299 * nr + 0.587 * ng + 0.114 * nb
            if luminance > 195.0:
                return argb(255, round(nr * 0.70), round(ng * 0.70), round(nb * 0.70))
        return argb(255, nr, ng, nb)
    if percent >= 20:
        return argb(255, 255, 200, 0)
    return argb(255, 255, 32, 32)


class GdiplusSession:
    def __init__(self) -> None:
        self._token = ctypes.c_void_p()
        si = _GdiplusStartupInput(1, None, 0, 0)
        status = _gdiplus.GdiplusStartup(ctypes.byref(self._token), ctypes.byref(si), None)
        if status != 0:
            raise RuntimeError(f"GdiplusStartup failed with status {status}")

    def close(self) -> None:
        if self._token.value:
            _gdiplus.GdiplusShutdown(self._token)
            self._token = ctypes.c_void_p()


def _create_rounded_rect_path(x: float, y: float, width: float, height: float, radius: float) -> ctypes.c_void_p:
    path = ctypes.c_void_p()
    _gdiplus.GdipCreatePath(FILL_MODE_ALTERNATE, ctypes.byref(path))
    d = radius * 2.0
    if d > width:
        d = width
    if d > height:
        d = height
    if d <= 0.1:
        _gdiplus.GdipAddPathRectangle(path, x, y, width, height)
        return path

    _gdiplus.GdipAddPathArc(path, x, y, d, d, 180.0, 90.0)
    _gdiplus.GdipAddPathArc(path, x + width - d, y, d, d, 270.0, 90.0)
    _gdiplus.GdipAddPathArc(path, x + width - d, y + height - d, d, d, 0.0, 90.0)
    _gdiplus.GdipAddPathArc(path, x, y + height - d, d, d, 90.0, 90.0)
    _gdiplus.GdipClosePathFigure(path)
    return path


def _create_solid_fill(color_argb: int) -> ctypes.c_void_p:
    brush = ctypes.c_void_p()
    _gdiplus.GdipCreateSolidFill(color_argb, ctypes.byref(brush))
    return brush


def _create_round_pen(color_argb: int, width: float) -> ctypes.c_void_p:
    pen = ctypes.c_void_p()
    _gdiplus.GdipCreatePen1(color_argb, width, UNIT_PIXEL, ctypes.byref(pen))
    _gdiplus.GdipSetPenStartCap(pen, LINE_CAP_ROUND)
    _gdiplus.GdipSetPenEndCap(pen, LINE_CAP_ROUND)
    _gdiplus.GdipSetPenLineJoin(pen, LINE_JOIN_ROUND)
    return pen


def _draw_keyboard_icon(g: ctypes.c_void_p, col_x: float, center_y: float, color_argb: int, dpi_scale: float) -> None:
    icon_box = 14.0 * dpi_scale
    s = icon_box / 24.0
    ox = col_x
    oy = center_y - icon_box / 2.0
    stroke = 2.0 * s
    dot_radius = stroke / 2.0

    pen = _create_round_pen(color_argb, stroke)
    dot = _create_solid_fill(color_argb)
    body = _create_rounded_rect_path(ox + 2.0 * s, oy + 4.0 * s, 20.0 * s, 16.0 * s, 2.0 * s)
    try:
        _gdiplus.GdipDrawPath(g, pen, body)

        y1 = oy + 8.0 * s - dot_radius
        for kx in (6.0, 10.0, 14.0, 18.0):
            _gdiplus.GdipFillEllipse(g, dot, ox + kx * s - dot_radius, y1, stroke, stroke)

        y2 = oy + 12.0 * s - dot_radius
        for kx in (8.0, 12.0, 16.0):
            _gdiplus.GdipFillEllipse(g, dot, ox + kx * s - dot_radius, y2, stroke, stroke)

        _gdiplus.GdipDrawLine(g, pen, ox + 7.0 * s, oy + 16.0 * s, ox + 17.0 * s, oy + 16.0 * s)
    finally:
        if body.value:
            _gdiplus.GdipDeletePath(body)
        if dot.value:
            _gdiplus.GdipDeleteBrush(dot)
        if pen.value:
            _gdiplus.GdipDeletePen(pen)


def _draw_mouse_icon(g: ctypes.c_void_p, col_x: float, center_y: float, color_argb: int, dpi_scale: float) -> None:
    icon_box = 14.0 * dpi_scale
    s = icon_box / 24.0
    ox = col_x
    oy = center_y - icon_box / 2.0
    stroke = 2.0 * s

    pen = _create_round_pen(color_argb, stroke)
    body = _create_rounded_rect_path(ox + 5.0 * s, oy + 2.0 * s, 14.0 * s, 20.0 * s, 7.0 * s)
    try:
        _gdiplus.GdipDrawPath(g, pen, body)
        _gdiplus.GdipDrawLine(g, pen, ox + 12.0 * s, oy + 6.0 * s, ox + 12.0 * s, oy + 10.0 * s)
    finally:
        if body.value:
            _gdiplus.GdipDeletePath(body)
        if pen.value:
            _gdiplus.GdipDeletePen(pen)


def _draw_segmented_battery_bar(
    g: ctypes.c_void_p,
    bar_x: int,
    bar_y: int,
    seg_w: int,
    seg_h: int,
    seg_gap: int,
    segment_count: int,
    corner_radius: float,
    display_pct: Optional[int],
    is_live: bool,
    normal_rgb: Tuple[int, int, int],
    is_dark_mode: bool,
) -> None:
    track_color = argb(255, 68, 68, 68) if is_dark_mode else argb(255, 170, 170, 170)
    fill_color = (
        get_bar_color(display_pct, is_live, normal_rgb, is_dark_mode)
        if display_pct is not None
        else track_color
    )

    track_brush = _create_solid_fill(track_color)
    fill_brush = _create_solid_fill(fill_color)
    try:
        for i in range(segment_count):
            sx = float(bar_x + i * (seg_w + seg_gap))
            seg_path = _create_rounded_rect_path(sx, float(bar_y), float(seg_w), float(seg_h), corner_radius)
            try:
                _gdiplus.GdipFillPath(g, track_brush, seg_path)
                if display_pct is not None:
                    ratio = KeyboardLedAlertController.compute_segment_fill_ratio(display_pct, i)
                    if ratio > 0.0:
                        if ratio >= 0.999:
                            _gdiplus.GdipFillPath(g, fill_brush, seg_path)
                        else:
                            state = ctypes.c_uint32(0)
                            _gdiplus.GdipSaveGraphics(g, ctypes.byref(state))
                            try:
                                _gdiplus.GdipSetClipPath(g, seg_path, COMBINE_MODE_REPLACE)
                                _gdiplus.GdipFillRectangle(
                                    g, fill_brush, sx, float(bar_y), max(1.0, seg_w * ratio), float(seg_h)
                                )
                            finally:
                                _gdiplus.GdipRestoreGraphics(g, state)
            finally:
                if seg_path.value:
                    _gdiplus.GdipDeletePath(seg_path)
    finally:
        if fill_brush.value:
            _gdiplus.GdipDeleteBrush(fill_brush)
        if track_brush.value:
            _gdiplus.GdipDeleteBrush(track_brush)


def _draw_device_row(
    g: ctypes.c_void_p,
    status: Optional[DeviceBatteryStatus],
    row_y: float,
    row_h: float,
    is_keyboard: bool,
    width: int,
    dpi_scale: float,
    is_dark_mode: bool,
    normal_rgb: Tuple[int, int, int],
    font: ctypes.c_void_p,
    str_fmt: ctypes.c_void_p,
) -> None:
    display_pct: Optional[int] = None
    is_live = False
    if status is not None:
        if status.is_online and status.battery_percent is not None:
            display_pct = status.battery_percent
            is_live = True
        elif status.dongle_connected and status.last_known_percent is not None:
            display_pct = status.last_known_percent
            is_live = False

    if is_live:
        icon_color = argb(235, 226, 232, 240) if is_dark_mode else argb(235, 30, 41, 59)
        text_color = argb(245, 241, 245, 249) if is_dark_mode else argb(245, 15, 23, 42)
    else:
        icon_color = argb(160, 148, 163, 184) if is_dark_mode else argb(170, 100, 116, 139)
        text_color = argb(170, 148, 163, 184) if is_dark_mode else argb(180, 100, 116, 139)

    icon_col_x = 9.0 * dpi_scale
    center_y = row_y + row_h / 2.0

    if is_keyboard:
        _draw_keyboard_icon(g, icon_col_x, center_y, icon_color, dpi_scale)
    else:
        _draw_mouse_icon(g, icon_col_x, center_y, icon_color, dpi_scale)

    segment_count = 10
    seg_w = max(2, round(7 * dpi_scale))
    seg_gap = max(1, round(1 * dpi_scale))
    seg_h = max(4, round(11 * dpi_scale))
    bar_x = round(29 * dpi_scale)
    bar_y = round(center_y - seg_h / 2.0)
    corner_radius = 1.5 * dpi_scale

    _draw_segmented_battery_bar(
        g,
        bar_x,
        bar_y,
        seg_w,
        seg_h,
        seg_gap,
        segment_count,
        corner_radius,
        display_pct,
        is_live,
        normal_rgb,
        is_dark_mode,
    )

    pct_text = f"{display_pct}%" if display_pct is not None else "--%"
    text_x = bar_x + segment_count * seg_w + (segment_count - 1) * seg_gap + 2.0 * dpi_scale
    text_w = max(36.0 * dpi_scale, width - text_x - 3.0 * dpi_scale)
    text_rect = _RectF(text_x, row_y - 1.0 * dpi_scale, text_w, row_h + 2.0 * dpi_scale)

    text_brush = _create_solid_fill(text_color)
    try:
        _gdiplus.GdipDrawString(
            g, pct_text, len(pct_text), font, ctypes.byref(text_rect), str_fmt, text_brush
        )
    finally:
        if text_brush.value:
            _gdiplus.GdipDeleteBrush(text_brush)


def render_widget_hbitmap(
    width: int,
    height: int,
    dpi_scale: float,
    kbd: Optional[DeviceBatteryStatus],
    mouse: Optional[DeviceBatteryStatus],
    is_dark_mode: bool,
    is_hovered: bool,
    is_dragging: bool,
    normal_rgb: Tuple[int, int, int],
) -> int:
    bmp = ctypes.c_void_p()
    g = ctypes.c_void_p()
    font_family = ctypes.c_void_p()
    font = ctypes.c_void_p()
    str_fmt = ctypes.c_void_p()
    hbitmap = wintypes.HBITMAP()

    try:
        if (
            _gdiplus.GdipCreateBitmapFromScan0(width, height, 0, PIXEL_FORMAT_32BPP_PARGB, None, ctypes.byref(bmp))
            != 0
            or not bmp.value
        ):
            return 0

        if _gdiplus.GdipGetImageGraphicsContext(bmp, ctypes.byref(g)) != 0 or not g.value:
            return 0

        _gdiplus.GdipSetSmoothingMode(g, SMOOTHING_MODE_ANTI_ALIAS)
        _gdiplus.GdipSetPixelOffsetMode(g, PIXEL_OFFSET_MODE_HIGH_QUALITY)
        _gdiplus.GdipSetTextRenderingHint(g, TEXT_RENDERING_HINT_ANTI_ALIAS_GRID_FIT)

        # Nearly-transparent fill keeps the entire widget hit-testable for hover/drag
        _gdiplus.GdipGraphicsClear(g, argb(1, 0, 0, 0))

        if is_hovered or is_dragging:
            hover_fill = argb(24, 255, 255, 255) if is_dark_mode else argb(20, 0, 0, 0)
            hover_path = _create_rounded_rect_path(
                5.0 * dpi_scale,
                3.0 * dpi_scale,
                width - 8.0 * dpi_scale,
                height - 6.0 * dpi_scale,
                6.0 * dpi_scale,
            )
            hover_brush = _create_solid_fill(hover_fill)
            try:
                _gdiplus.GdipFillPath(g, hover_brush, hover_path)
            finally:
                if hover_brush.value:
                    _gdiplus.GdipDeleteBrush(hover_brush)
                if hover_path.value:
                    _gdiplus.GdipDeletePath(hover_path)

        div_left = argb(255, 80, 80, 80) if is_dark_mode else argb(255, 160, 160, 160)
        div_right = argb(255, 40, 40, 40) if is_dark_mode else argb(255, 230, 230, 230)
        div_h = min(round(25 * dpi_scale), max(1, height - round(12 * dpi_scale)))
        div_y = (height - div_h) // 2
        b1 = _create_solid_fill(div_left)
        b2 = _create_solid_fill(div_right)
        try:
            _gdiplus.GdipFillRectangle(g, b1, 0.0, float(div_y), float(round(2 * dpi_scale)), float(div_h))
            _gdiplus.GdipFillRectangle(
                g, b2, float(round(2 * dpi_scale)), float(div_y), float(round(1 * dpi_scale)), float(div_h)
            )
        finally:
            if b2.value:
                _gdiplus.GdipDeleteBrush(b2)
            if b1.value:
                _gdiplus.GdipDeleteBrush(b1)

        _gdiplus.GdipCreateFontFamilyFromName("Segoe UI", None, ctypes.byref(font_family))
        _gdiplus.GdipCreateFont(font_family, 11.67 * dpi_scale, FONT_STYLE_BOLD, UNIT_PIXEL, ctypes.byref(font))
        _gdiplus.GdipCreateStringFormat(STRING_FORMAT_FLAGS_NO_WRAP, 0, ctypes.byref(str_fmt))
        _gdiplus.GdipSetStringFormatAlign(str_fmt, STRING_ALIGNMENT_FAR)
        _gdiplus.GdipSetStringFormatLineAlign(str_fmt, STRING_ALIGNMENT_CENTER)

        row_h = 13.0 * dpi_scale
        if height < round(46 * dpi_scale):
            row_gap = 4.0 * dpi_scale
            row1_y = max(1.0, (height - row_h * 2.0 - row_gap) / 2.0)
            row2_y = row1_y + row_h + row_gap
        else:
            row1_y = 5.0 * dpi_scale
            row2_y = 28.0 * dpi_scale

        _draw_device_row(
            g, kbd, row1_y, row_h, True, width, dpi_scale, is_dark_mode, normal_rgb, font, str_fmt
        )
        _draw_device_row(
            g, mouse, row2_y, row_h, False, width, dpi_scale, is_dark_mode, normal_rgb, font, str_fmt
        )

        _gdiplus.GdipCreateHBITMAPFromBitmap(bmp, ctypes.byref(hbitmap), 0)
        return int(hbitmap.value or 0)
    finally:
        if str_fmt.value:
            _gdiplus.GdipDeleteStringFormat(str_fmt)
        if font.value:
            _gdiplus.GdipDeleteFont(font)
        if font_family.value:
            _gdiplus.GdipDeleteFontFamily(font_family)
        if g.value:
            _gdiplus.GdipDeleteGraphics(g)
        if bmp.value:
            _gdiplus.GdipDisposeImage(bmp)


def _draw_mini_tray_bar(
    g: ctypes.c_void_p,
    st: Optional[DeviceBatteryStatus],
    y: int,
    normal_rgb: Tuple[int, int, int],
) -> None:
    track = _create_solid_fill(argb(255, 63, 63, 70))
    try:
        _gdiplus.GdipFillRectangle(g, track, 3.0, float(y), 10.0, 3.0)
    finally:
        if track.value:
            _gdiplus.GdipDeleteBrush(track)

    pct: Optional[int] = None
    live = False
    if st is not None:
        if st.is_online and st.battery_percent is not None:
            pct = st.battery_percent
            live = True
        elif st.dongle_connected and st.last_known_percent is not None:
            pct = st.last_known_percent

    if pct is not None and pct > 0:
        w = max(1, round(10.0 * pct / 100.0))
        fill = _create_solid_fill(get_bar_color(pct, live, normal_rgb, True))
        try:
            _gdiplus.GdipFillRectangle(g, fill, 3.0, float(y), float(w), 3.0)
        finally:
            if fill.value:
                _gdiplus.GdipDeleteBrush(fill)


def render_tray_hicon(
    kbd: Optional[DeviceBatteryStatus],
    mouse: Optional[DeviceBatteryStatus],
    normal_rgb: Tuple[int, int, int],
) -> int:
    bmp = ctypes.c_void_p()
    g = ctypes.c_void_p()
    hicon = wintypes.HICON()
    try:
        if _gdiplus.GdipCreateBitmapFromScan0(16, 16, 0, PIXEL_FORMAT_32BPP_ARGB, None, ctypes.byref(bmp)) != 0:
            return 0
        if _gdiplus.GdipGetImageGraphicsContext(bmp, ctypes.byref(g)) != 0:
            return 0

        _gdiplus.GdipSetSmoothingMode(g, SMOOTHING_MODE_ANTI_ALIAS)
        _gdiplus.GdipGraphicsClear(g, argb(0, 0, 0, 0))

        bg = _create_rounded_rect_path(0.5, 0.5, 14.0, 14.0, 3.0)
        bg_brush = _create_solid_fill(argb(245, 24, 24, 27))
        border = _create_round_pen(argb(220, 82, 82, 91), 1.0)
        try:
            _gdiplus.GdipFillPath(g, bg_brush, bg)
            _gdiplus.GdipDrawPath(g, border, bg)
        finally:
            if border.value:
                _gdiplus.GdipDeletePen(border)
            if bg_brush.value:
                _gdiplus.GdipDeleteBrush(bg_brush)
            if bg.value:
                _gdiplus.GdipDeletePath(bg)

        _draw_mini_tray_bar(g, kbd, 4, normal_rgb)
        _draw_mini_tray_bar(g, mouse, 9, normal_rgb)

        _gdiplus.GdipCreateHICONFromBitmap(bmp, ctypes.byref(hicon))
        return int(hicon.value or 0)
    finally:
        if g.value:
            _gdiplus.GdipDeleteGraphics(g)
        if bmp.value:
            _gdiplus.GdipDisposeImage(bmp)
