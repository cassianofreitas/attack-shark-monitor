from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import List, Optional, Tuple


class Rect:
    def __init__(self, left: int = 0, top: int = 0, width: int = 0, height: int = 0) -> None:
        self.left = int(left)
        self.top = int(top)
        self.width = int(width)
        self.height = int(height)

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    @property
    def is_empty(self) -> bool:
        return self.width <= 0 or self.height <= 0

    def contains(self, x: int, y: int) -> bool:
        return self.left <= x < self.right and self.top <= y < self.bottom

    def intersects(self, other: Rect) -> bool:
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )

    def intersect(self, other: Rect) -> Rect:
        l = max(self.left, other.left)
        t = max(self.top, other.top)
        r = min(self.right, other.right)
        b = min(self.bottom, other.bottom)
        if r <= l or b <= t:
            return Rect(0, 0, 0, 0)
        return Rect(l, t, r - l, b - t)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Rect):
            return False
        return (
            self.left == other.left
            and self.top == other.top
            and self.width == other.width
            and self.height == other.height
        )


class XInterval:
    def __init__(self, start: int, end: int) -> None:
        self.start = int(start)
        self.end = int(end)


class TaskbarInfo:
    def __init__(
        self,
        device_name: str = "",
        is_primary: bool = False,
        taskbar_hwnd: int = 0,
        monitor_bounds: Optional[Rect] = None,
        taskbar_rect: Optional[Rect] = None,
        anchor_right: int = 0,
        dpi_scale: float = 1.0,
    ) -> None:
        self.device_name = device_name
        self.is_primary = is_primary
        self.taskbar_hwnd = int(taskbar_hwnd)
        self.monitor_bounds = monitor_bounds or Rect()
        self.taskbar_rect = taskbar_rect or Rect()
        self.anchor_right = int(anchor_right)
        self.dpi_scale = float(dpi_scale)


class _NativeTaskbarWindow:
    def __init__(self, hwnd: int, rect: Rect, is_primary_class: bool) -> None:
        self.hwnd = hwnd
        self.rect = rect
        self.is_primary_class = is_primary_class


class _ScreenInfo:
    def __init__(self, device_name: str, is_primary: bool, bounds: Rect, working_area: Rect) -> None:
        self.device_name = device_name
        self.is_primary = is_primary
        self.bounds = bounds
        self.working_area = working_area


class _MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", wintypes.WCHAR * 32),
    ]


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_str(cls, s: str) -> _GUID:
        clean = s.strip("{}").replace("-", "")
        d1 = int(clean[0:8], 16)
        d2 = int(clean[8:12], 16)
        d3 = int(clean[12:16], 16)
        d4 = (ctypes.c_ubyte * 8)(*[int(clean[16 + i * 2 : 18 + i * 2], 16) for i in range(8)])
        return cls(d1, d2, d3, d4)


class _VARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", ctypes.c_ushort),
        ("wReserved1", ctypes.c_ushort),
        ("wReserved2", ctypes.c_ushort),
        ("wReserved3", ctypes.c_ushort),
        ("lVal", ctypes.c_long),
        ("pad1", ctypes.c_long),
        ("pad2", ctypes.c_ulonglong),
    ]


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_ole32 = ctypes.WinDLL("ole32", use_last_error=True)

try:
    _shcore = ctypes.WinDLL("shcore", use_last_error=True)
    _shcore.GetDpiForMonitor.argtypes = [
        wintypes.HMONITOR,
        ctypes.c_int,
        ctypes.POINTER(wintypes.UINT),
        ctypes.POINTER(wintypes.UINT),
    ]
    _shcore.GetDpiForMonitor.restype = ctypes.c_long
except Exception:
    _shcore = None

_ENUMWINDOWS_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_MONITORENUM_PROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
)

_user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.c_void_p, _MONITORENUM_PROC, wintypes.LPARAM]
_user32.EnumDisplayMonitors.restype = wintypes.BOOL

_user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFOEXW)]
_user32.GetMonitorInfoW.restype = wintypes.BOOL

_user32.EnumWindows.argtypes = [_ENUMWINDOWS_PROC, wintypes.LPARAM]
_user32.EnumWindows.restype = wintypes.BOOL

_user32.EnumChildWindows.argtypes = [wintypes.HWND, _ENUMWINDOWS_PROC, wintypes.LPARAM]
_user32.EnumChildWindows.restype = wintypes.BOOL

_user32.IsWindow.argtypes = [wintypes.HWND]
_user32.IsWindow.restype = wintypes.BOOL

_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.restype = wintypes.BOOL

_user32.IsZoomed.argtypes = [wintypes.HWND]
_user32.IsZoomed.restype = wintypes.BOOL

_user32.IsIconic.argtypes = [wintypes.HWND]
_user32.IsIconic.restype = wintypes.BOOL

_user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.GetWindowLongW.restype = ctypes.c_long

_user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user32.GetWindowRect.restype = wintypes.BOOL

_user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.GetClassNameW.restype = ctypes.c_int

_user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowExW.restype = wintypes.HWND

_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.GetWindowThreadProcessId.restype = wintypes.DWORD

_user32.GetForegroundWindow.argtypes = []
_user32.GetForegroundWindow.restype = wintypes.HWND

_user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
_user32.MonitorFromPoint.restype = wintypes.HMONITOR

_user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetWindow.restype = wintypes.HWND

_dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
_dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long

_kernel32.GetCurrentProcessId.argtypes = []
_kernel32.GetCurrentProcessId.restype = wintypes.DWORD

_ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
_ole32.CoInitializeEx.restype = ctypes.c_long

_ole32.CoUninitialize.argtypes = []
_ole32.CoUninitialize.restype = None

_ole32.CoCreateInstance.argtypes = [
    ctypes.POINTER(_GUID),
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(_GUID),
    ctypes.POINTER(ctypes.c_void_p),
]
_ole32.CoCreateInstance.restype = ctypes.c_long

_CLSID_CUIAutomation = _GUID.from_str("{FF48DBA4-60EF-4201-AA87-54103EEF594E}")
_IID_IUIAutomation = _GUID.from_str("{30CBE57D-D9D0-452A-AB13-7AC5AC4825EE}")

_CLSCTX_INPROC_SERVER = 0x1
_COINIT_APARTMENTTHREADED = 0x2
_RPC_E_CHANGED_MODE = -2147417850  # 0x80010106

_UIA_ControlTypePropertyId = 30003
_UIA_IsOffscreenPropertyId = 30022
_UIA_BoundingRectanglePropertyId = 30001
_UIA_ButtonControlTypeId = 50000
_UIA_EditControlTypeId = 50004
_TreeScope_Element = 1
_TreeScope_Descendants = 4
_AutomationElementMode_None = 0
_VT_I4 = 3

MONITORINFOF_PRIMARY = 0x00000001
MONITOR_DEFAULTTONEAREST = 2
MDT_EFFECTIVE_DPI = 0
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
GW_HWNDPREV = 3
GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_CAPTION = 0x00C00000
WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

_IGNORED_OVERLAY_CLASSES = {
    s.lower()
    for s in (
        "Shell_TrayWnd",
        "Shell_SecondaryTrayWnd",
        "Progman",
        "WorkerW",
        "Touch Tooltip Window",
        "Windows.UI.Core.CoreWindow",
        "XamlExplorerHostIslandWindow",
        "ForegroundStaging",
        "ApplicationManager_DesktopShellWindow",
        "TaskListThumbnailWnd",
        "NotifyIconOverflowWindow",
        "TopLevelWindowForOverflowXamlIsland",
        "UAC_InputIndicatorOverlayWnd",
        "UAC Input Indicator",
        "MultitaskingViewFrame",
        "TaskSwitcherWnd",
        "Xaml_WindowedPopupClass",
    )
}


def _com_vtbl(ptr: int) -> ctypes.POINTER(ctypes.c_void_p):
    return ctypes.cast(ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))


def _com_release(ptr: Optional[int]) -> None:
    if ptr:
        try:
            vtbl = _com_vtbl(ptr)
            fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
            fn(ptr)
        except Exception:
            pass


class TaskbarLayoutEngine:
    @staticmethod
    def merge_intervals(raw: Optional[List[XInterval]], min_bound: int, max_bound: int) -> List[XInterval]:
        clamped: List[XInterval] = []
        if raw is not None and max_bound > min_bound:
            for item in raw:
                s = max(item.start, min_bound)
                e = min(item.end, max_bound)
                if e > s:
                    clamped.append(XInterval(s, e))

        if not clamped:
            return clamped

        clamped.sort(key=lambda iv: (iv.start, iv.end))
        merged: List[XInterval] = []
        current = clamped[0]
        for nxt in clamped[1:]:
            if nxt.start <= current.end:
                if nxt.end > current.end:
                    current.end = nxt.end
            else:
                merged.append(current)
                current = nxt
        merged.append(current)
        return merged

    @classmethod
    def resolve_safe_x(
        cls,
        track_left: int,
        track_right: int,
        widget_width: int,
        desired_left: int,
        obstacles: Optional[List[XInterval]],
        padding: int,
    ) -> int:
        if track_right - track_left < widget_width:
            return track_left

        max_left = track_right - widget_width
        clamped_desired = cls._clamp(desired_left, track_left, max_left)
        pad = max(0, padding)

        found, best_x = cls._try_find_best_gap_x(
            track_left, track_right, widget_width, clamped_desired, obstacles, pad
        )
        if found:
            return best_x

        if pad > 0:
            found, best_x = cls._try_find_best_gap_x(
                track_left, track_right, widget_width, clamped_desired, obstacles, 0
            )
            if found:
                return best_x

        return clamped_desired

    @classmethod
    def _try_find_best_gap_x(
        cls,
        track_left: int,
        track_right: int,
        widget_width: int,
        clamped_desired: int,
        obstacles: Optional[List[XInterval]],
        pad: int,
    ) -> Tuple[bool, int]:
        if not obstacles:
            return True, clamped_desired

        if pad > 0:
            source = [XInterval(o.start - pad, o.end + pad) for o in obstacles]
        else:
            source = obstacles

        merged = cls.merge_intervals(source, track_left, track_right)
        if not merged:
            return True, clamped_desired

        found = False
        best_x = clamped_desired
        best_dist = 0x7FFFFFFF
        cursor = track_left

        for iv in merged:
            if iv.start > cursor:
                found, best_x, best_dist = cls._evaluate_gap(
                    cursor, iv.start, widget_width, clamped_desired, found, best_x, best_dist
                )
            if iv.end > cursor:
                cursor = iv.end

        if track_right > cursor:
            found, best_x, best_dist = cls._evaluate_gap(
                cursor, track_right, widget_width, clamped_desired, found, best_x, best_dist
            )

        return found, best_x

    @classmethod
    def _evaluate_gap(
        cls,
        gap_start: int,
        gap_end: int,
        widget_width: int,
        clamped_desired: int,
        found: bool,
        best_x: int,
        best_dist: int,
    ) -> Tuple[bool, int, int]:
        if gap_end - gap_start < widget_width:
            return found, best_x, best_dist

        candidate = cls._clamp(clamped_desired, gap_start, gap_end - widget_width)
        dist = abs(candidate - clamped_desired)
        if not found or dist < best_dist:
            return True, candidate, dist
        return found, best_x, best_dist

    @classmethod
    def get_all_taskbars(cls) -> List[TaskbarInfo]:
        native_bars = cls._enumerate_native_taskbars()
        screens = cls._get_all_screens()
        result: List[TaskbarInfo] = []

        for scr in screens:
            matched = cls._match_taskbar_to_screen(scr, native_bars)
            tb_rect = Rect()
            hwnd = 0
            anchor_right = 0

            if matched is not None:
                hwnd = matched.hwnd
                tb_rect = matched.rect
                anchor_right = tb_rect.right

                notify_wnd = _user32.FindWindowExW(hwnd, None, "TrayNotifyWnd", None)
                if notify_wnd:
                    notify_rect = wintypes.RECT()
                    if (
                        _user32.GetWindowRect(notify_wnd, ctypes.byref(notify_rect))
                        and notify_rect.left > tb_rect.left
                        and notify_rect.left <= tb_rect.right
                    ):
                        anchor_right = notify_rect.left
            else:
                tb_rect = cls._derive_taskbar_from_working_area(scr)
                if tb_rect.is_empty:
                    if scr.is_primary:
                        fallback_h = 48
                        tb_rect = Rect(
                            scr.bounds.left, scr.bounds.bottom - fallback_h, scr.bounds.width, fallback_h
                        )
                    else:
                        continue
                anchor_right = tb_rect.right

            scale = cls._query_monitor_dpi_scale(scr.bounds, tb_rect)
            result.append(
                TaskbarInfo(
                    device_name=scr.device_name,
                    is_primary=scr.is_primary,
                    taskbar_hwnd=hwnd,
                    monitor_bounds=scr.bounds,
                    taskbar_rect=tb_rect,
                    anchor_right=anchor_right,
                    dpi_scale=scale,
                )
            )

        if not result and screens:
            scr = screens[0]
            tb_rect = Rect(scr.bounds.left, scr.bounds.bottom - 48, scr.bounds.width, 48)
            result.append(
                TaskbarInfo(
                    device_name=scr.device_name,
                    is_primary=scr.is_primary,
                    taskbar_hwnd=0,
                    monitor_bounds=scr.bounds,
                    taskbar_rect=tb_rect,
                    anchor_right=tb_rect.right,
                    dpi_scale=1.0,
                )
            )

        return result

    @staticmethod
    def find_taskbar_by_device_name(
        taskbars: Optional[List[TaskbarInfo]], device_name: Optional[str]
    ) -> Optional[TaskbarInfo]:
        if not taskbars:
            return None

        if device_name:
            target_low = device_name.lower()
            for tb in taskbars:
                if tb.device_name.lower() == target_low:
                    return tb

        for tb in taskbars:
            if tb.is_primary:
                return tb

        return taskbars[0]

    @classmethod
    def find_taskbar_for_point(
        cls, taskbars: Optional[List[TaskbarInfo]], x: int, y: int
    ) -> Optional[TaskbarInfo]:
        if not taskbars:
            return None

        for tb in taskbars:
            if tb.taskbar_rect.contains(x, y):
                return tb

        for tb in taskbars:
            if tb.monitor_bounds.contains(x, y):
                return tb

        nearest = taskbars[0]
        best_dist = float("inf")
        for tb in taskbars:
            mb = tb.monitor_bounds
            cx = cls._clamp(x, mb.left, mb.right)
            cy = cls._clamp(y, mb.top, mb.bottom)
            dx = x - cx
            dy = y - cy
            d = dx * dx + dy * dy
            if d < best_dist:
                best_dist = d
                nearest = tb

        return nearest

    @classmethod
    def get_obstacles(cls, taskbar: Optional[TaskbarInfo], own_handle: int) -> List[XInterval]:
        _, obstacles = cls.try_get_obstacles(taskbar, own_handle)
        return obstacles

    @classmethod
    def try_get_obstacles(
        cls, taskbar: Optional[TaskbarInfo], own_handle: int
    ) -> Tuple[bool, List[XInterval]]:
        obstacles: List[XInterval] = []
        if taskbar is None:
            return True, obstacles

        uia_completed = True
        tb = taskbar.taskbar_rect
        if taskbar.taskbar_hwnd:
            uia_completed = cls._collect_uia_obstacles(taskbar.taskbar_hwnd, tb, obstacles)
            if not obstacles:
                cls._collect_win32_child_fallback(taskbar.taskbar_hwnd, tb, obstacles)

        cls._collect_third_party_widget_obstacles(taskbar.taskbar_hwnd, tb, own_handle, obstacles)
        return uia_completed, obstacles

    @staticmethod
    def has_overlap(
        left: int, width: int, obstacles: Optional[List[XInterval]], tolerance: int
    ) -> bool:
        if not obstacles:
            return False

        tol = max(0, tolerance)
        a_start = left + tol
        a_end = left + width - tol
        if a_end <= a_start:
            return False

        for obs in obstacles:
            if obs.end > a_start and obs.start < a_end:
                return True
        return False

    @staticmethod
    def is_window_behind_taskbar(own_handle: int, taskbar_hwnd: int) -> bool:
        if not own_handle:
            return False

        if (_user32.GetWindowLongW(own_handle, GWL_EXSTYLE) & WS_EX_TOPMOST) == 0:
            return True

        if not taskbar_hwnd or not _user32.IsWindow(taskbar_hwnd):
            return False

        cur = _user32.GetWindow(own_handle, GW_HWNDPREV)
        steps = 0
        while cur and steps < 512:
            if cur == taskbar_hwnd:
                return True
            cur = _user32.GetWindow(cur, GW_HWNDPREV)
            steps += 1

        return False

    @staticmethod
    def rect_covers_rect(outer: Rect, inner: Rect, tolerance: int) -> bool:
        if outer.width <= 0 or outer.height <= 0 or inner.width <= 0 or inner.height <= 0:
            return False
        tol = max(0, tolerance)
        return (
            outer.left <= inner.left + tol
            and outer.top <= inner.top + tol
            and outer.right >= inner.right - tol
            and outer.bottom >= inner.bottom - tol
        )

    @staticmethod
    def compute_monitor_work_area(monitor_bounds: Rect, taskbar_rect: Rect) -> Rect:
        if taskbar_rect.width <= 0 or taskbar_rect.height <= 0:
            return monitor_bounds

        mid_y = monitor_bounds.top + monitor_bounds.height // 2
        if taskbar_rect.top > mid_y:
            return Rect(
                monitor_bounds.left,
                monitor_bounds.top,
                monitor_bounds.width,
                max(0, taskbar_rect.top - monitor_bounds.top),
            )
        if taskbar_rect.bottom < mid_y:
            return Rect(
                monitor_bounds.left,
                taskbar_rect.bottom,
                monitor_bounds.width,
                max(0, monitor_bounds.bottom - taskbar_rect.bottom),
            )
        return monitor_bounds

    @classmethod
    def is_monitor_covered_by_fullscreen(cls, taskbar: Optional[TaskbarInfo], own_handle: int) -> bool:
        if taskbar is None:
            return False

        try:
            fg = _user32.GetForegroundWindow()
            if taskbar.taskbar_hwnd and fg == taskbar.taskbar_hwnd:
                return False

            mb = taskbar.monitor_bounds
            work_area = cls.compute_monitor_work_area(mb, taskbar.taskbar_rect)
            covered = [False]
            raw_rect = wintypes.RECT()
            ext_rect = wintypes.RECT()
            cloaked = ctypes.c_int(0)
            cls_buf = ctypes.create_unicode_buffer(128)
            rect_size = ctypes.sizeof(wintypes.RECT)

            def enum_cb(h: int, lparam: int) -> bool:
                if h == own_handle or h == taskbar.taskbar_hwnd:
                    return True
                if not _user32.IsWindowVisible(h) or _user32.IsIconic(h):
                    return True

                ex_style = _user32.GetWindowLongW(h, GWL_EXSTYLE)
                if (ex_style & (WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)) != 0:
                    return True

                # Cheap rect pre-filter before any DWM IPC or class name lookup
                if not _user32.GetWindowRect(h, ctypes.byref(raw_rect)):
                    return True

                if (
                    raw_rect.right <= mb.left
                    or raw_rect.left >= mb.right
                    or raw_rect.bottom <= mb.top
                    or raw_rect.top >= mb.bottom
                ):
                    return True

                if (
                    raw_rect.left > work_area.left + 16
                    or raw_rect.top > work_area.top + 16
                    or raw_rect.right < work_area.right - 16
                    or raw_rect.bottom < work_area.bottom - 16
                ):
                    return True

                if (
                    _dwmapi.DwmGetWindowAttribute(h, DWMWA_CLOAKED, ctypes.byref(cloaked), 4) == 0
                    and cloaked.value != 0
                ):
                    return True

                cls_len = _user32.GetClassNameW(h, cls_buf, 128)
                cls_name = cls_buf.value[:cls_len] if cls_len > 0 else ""
                if cls._is_ignored_overlay_class(cls_name):
                    return True

                if (
                    _dwmapi.DwmGetWindowAttribute(h, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(ext_rect), rect_size)
                    == 0
                ):
                    win_rect = Rect(ext_rect.left, ext_rect.top, ext_rect.right - ext_rect.left, ext_rect.bottom - ext_rect.top)
                else:
                    win_rect = Rect(raw_rect.left, raw_rect.top, raw_rect.right - raw_rect.left, raw_rect.bottom - raw_rect.top)

                if cls.rect_covers_rect(win_rect, mb, 2):
                    is_normal_max = bool(_user32.IsZoomed(h)) and (
                        (_user32.GetWindowLongW(h, GWL_STYLE) & WS_CAPTION) == WS_CAPTION
                    )
                    covered[0] = not is_normal_max
                    return False

                if cls.rect_covers_rect(win_rect, work_area, 8):
                    covered[0] = False
                    return False

                return True

            cb = _ENUMWINDOWS_PROC(enum_cb)
            _user32.EnumWindows(cb, 0)
            return covered[0]
        except Exception:
            return False

    @classmethod
    def _collect_uia_obstacles(cls, taskbar_hwnd: int, tb: Rect, obstacles: List[XInterval]) -> bool:
        start_count = len(obstacles)
        hr_init = _ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
        did_init = hr_init in (0, 1)  # S_OK or S_FALSE

        uia = ctypes.c_void_p()
        root = ctypes.c_void_p()
        cond_btn = ctypes.c_void_p()
        cond_edit = ctypes.c_void_p()
        cond_or = ctypes.c_void_p()
        cache_req = ctypes.c_void_p()
        items = ctypes.c_void_p()

        try:
            if hr_init < 0 and hr_init != _RPC_E_CHANGED_MODE:
                return False

            hr = _ole32.CoCreateInstance(
                ctypes.byref(_CLSID_CUIAutomation),
                None,
                _CLSCTX_INPROC_SERVER,
                ctypes.byref(_IID_IUIAutomation),
                ctypes.byref(uia),
            )
            if hr != 0 or not uia.value:
                return False

            uia_vt = _com_vtbl(uia.value)

            # IUIAutomation::ElementFromHandle (slot 6)
            element_from_handle = ctypes.WINFUNCTYPE(
                ctypes.c_long, ctypes.c_void_p, wintypes.HWND, ctypes.POINTER(ctypes.c_void_p)
            )(uia_vt[6])
            if element_from_handle(uia.value, taskbar_hwnd, ctypes.byref(root)) != 0 or not root.value:
                return False

            # IUIAutomation::CreatePropertyCondition (slot 23)
            # Win64 ABI passes 24-byte VARIANT by reference
            create_prop_cond = ctypes.WINFUNCTYPE(
                ctypes.c_long,
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.POINTER(_VARIANT),
                ctypes.POINTER(ctypes.c_void_p),
            )(uia_vt[23])

            v_btn = _VARIANT(vt=_VT_I4, lVal=_UIA_ButtonControlTypeId)
            v_edit = _VARIANT(vt=_VT_I4, lVal=_UIA_EditControlTypeId)

            if (
                create_prop_cond(uia.value, _UIA_ControlTypePropertyId, ctypes.byref(v_btn), ctypes.byref(cond_btn)) != 0
                or not cond_btn.value
            ):
                return False
            if (
                create_prop_cond(uia.value, _UIA_ControlTypePropertyId, ctypes.byref(v_edit), ctypes.byref(cond_edit)) != 0
                or not cond_edit.value
            ):
                return False

            # IUIAutomation::CreateOrCondition (slot 28)
            create_or_cond = ctypes.WINFUNCTYPE(
                ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
            )(uia_vt[28])
            if create_or_cond(uia.value, cond_btn.value, cond_edit.value, ctypes.byref(cond_or)) != 0 or not cond_or.value:
                return False

            # IUIAutomation::CreateCacheRequest (slot 20)
            create_cache_req = ctypes.WINFUNCTYPE(
                ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
            )(uia_vt[20])
            if create_cache_req(uia.value, ctypes.byref(cache_req)) != 0 or not cache_req.value:
                return False

            cr_vt = _com_vtbl(cache_req.value)
            put_mode = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_int)(cr_vt[11])
            put_scope = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_int)(cr_vt[7])
            add_prop = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_int)(cr_vt[3])

            put_mode(cache_req.value, _AutomationElementMode_None)
            put_scope(cache_req.value, _TreeScope_Element)
            add_prop(cache_req.value, _UIA_IsOffscreenPropertyId)
            add_prop(cache_req.value, _UIA_BoundingRectanglePropertyId)

            # IUIAutomationElement::FindAllBuildCache (slot 8)
            root_vt = _com_vtbl(root.value)
            find_all_build_cache = ctypes.WINFUNCTYPE(
                ctypes.c_long,
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p),
            )(root_vt[8])
            if (
                find_all_build_cache(root.value, _TreeScope_Descendants, cond_or.value, cache_req.value, ctypes.byref(items)) != 0
                or not items.value
            ):
                return False

            arr_vt = _com_vtbl(items.value)
            get_length = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int))(arr_vt[3])
            get_element = ctypes.WINFUNCTYPE(
                ctypes.c_long, ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)
            )(arr_vt[4])

            count = ctypes.c_int(0)
            if get_length(items.value, ctypes.byref(count)) != 0:
                return False

            max_width = tb.width * 0.45
            for idx in range(count.value):
                el = ctypes.c_void_p()
                if get_element(items.value, idx, ctypes.byref(el)) != 0 or not el.value:
                    continue
                try:
                    el_vt = _com_vtbl(el.value)
                    get_offscreen = ctypes.WINFUNCTYPE(
                        ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL)
                    )(el_vt[70])
                    offscreen = wintypes.BOOL(0)
                    if get_offscreen(el.value, ctypes.byref(offscreen)) != 0 or offscreen.value:
                        continue

                    get_bounds = ctypes.WINFUNCTYPE(
                        ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT)
                    )(el_vt[75])
                    r = wintypes.RECT()
                    if get_bounds(el.value, ctypes.byref(r)) != 0:
                        continue

                    w = r.right - r.left
                    h = r.bottom - r.top
                    if w <= 1 or h <= 1 or w > max_width:
                        continue

                    if r.top < tb.top - 6 or r.bottom > tb.bottom + 6:
                        continue

                    obstacles.append(XInterval(r.left, r.right))
                finally:
                    _com_release(el.value)

            return True
        except Exception:
            del obstacles[start_count:]
            return False
        finally:
            _com_release(items.value)
            _com_release(cache_req.value)
            _com_release(cond_or.value)
            _com_release(cond_edit.value)
            _com_release(cond_btn.value)
            _com_release(root.value)
            _com_release(uia.value)
            if did_init:
                _ole32.CoUninitialize()

    @staticmethod
    def _collect_win32_child_fallback(taskbar_hwnd: int, tb: Rect, obstacles: List[XInterval]) -> None:
        class_names = ("TrayNotifyWnd", "Start", "ClockButton", "MSTaskSwWClass")
        max_width = int(tb.width * 0.55)

        for cls_name in class_names:
            child = _user32.FindWindowExW(taskbar_hwnd, None, cls_name, None)
            if not child or not _user32.IsWindowVisible(child):
                continue
            r = wintypes.RECT()
            if _user32.GetWindowRect(child, ctypes.byref(r)):
                w = r.right - r.left
                if 1 < w <= max_width and r.bottom > tb.top and r.top < tb.bottom:
                    obstacles.append(XInterval(r.left, r.right))

    @classmethod
    def _collect_third_party_widget_obstacles(
        cls, taskbar_hwnd: int, tb: Rect, own_handle: int, obstacles: List[XInterval]
    ) -> None:
        self_pid = _kernel32.GetCurrentProcessId()
        explorer_pid = wintypes.DWORD(0)
        if taskbar_hwnd:
            _user32.GetWindowThreadProcessId(taskbar_hwnd, ctypes.byref(explorer_pid))

        max_width = int(tb.width * 0.45)

        def top_cb(h: int, lparam: int) -> bool:
            if h == own_handle or h == taskbar_hwnd or not _user32.IsWindowVisible(h) or _user32.IsIconic(h):
                return True

            r = wintypes.RECT()
            if not _user32.GetWindowRect(h, ctypes.byref(r)):
                return True

            w = r.right - r.left
            height = r.bottom - r.top
            if (
                w <= 8
                or w >= max_width
                or height <= 8
                or height > tb.height + 20
                or r.right <= tb.left
                or r.left >= tb.right
                or r.bottom <= tb.top + 4
                or r.top >= tb.bottom - 4
            ):
                return True

            if (_user32.GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOPMOST) == 0:
                return True

            pid = wintypes.DWORD(0)
            _user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value == self_pid or (explorer_pid.value != 0 and pid.value == explorer_pid.value):
                return True

            if cls._is_window_cloaked(h):
                return True

            cls_name = cls.get_window_class_name_safe(h)
            if cls._is_ignored_overlay_class(cls_name):
                return True

            obstacles.append(XInterval(r.left, r.right))
            return True

        cb_top = _ENUMWINDOWS_PROC(top_cb)
        _user32.EnumWindows(cb_top, 0)

        if taskbar_hwnd:
            def child_cb(h: int, lparam: int) -> bool:
                if h == own_handle or not _user32.IsWindowVisible(h):
                    return True
                r = wintypes.RECT()
                if not _user32.GetWindowRect(h, ctypes.byref(r)):
                    return True
                w = r.right - r.left
                height = r.bottom - r.top
                if w <= 8 or w >= max_width or height <= 8 or r.right <= tb.left or r.left >= tb.right:
                    return True

                pid = wintypes.DWORD(0)
                _user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if pid.value == self_pid or (explorer_pid.value != 0 and pid.value == explorer_pid.value):
                    return True

                if cls._is_window_cloaked(h):
                    return True

                obstacles.append(XInterval(r.left, r.right))
                return True

            cb_child = _ENUMWINDOWS_PROC(child_cb)
            _user32.EnumChildWindows(taskbar_hwnd, cb_child, 0)

    @staticmethod
    def _is_window_cloaked(hwnd: int) -> bool:
        try:
            cloaked = ctypes.c_int(0)
            if _dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), 4) == 0:
                return cloaked.value != 0
        except Exception:
            pass
        return False

    @staticmethod
    def _is_ignored_overlay_class(cls_name: str) -> bool:
        if not cls_name:
            return False
        low = cls_name.lower()
        if low in _IGNORED_OVERLAY_CLASSES:
            return True
        return "tooltips_class32" in low

    @classmethod
    def _enumerate_native_taskbars(cls) -> List[_NativeTaskbarWindow]:
        bars: List[_NativeTaskbarWindow] = []
        cls._collect_taskbars_by_class("Shell_TrayWnd", True, bars)
        cls._collect_taskbars_by_class("Shell_SecondaryTrayWnd", False, bars)
        return bars

    @staticmethod
    def _collect_taskbars_by_class(
        class_name: str, is_primary_class: bool, bars: List[_NativeTaskbarWindow]
    ) -> None:
        h = 0
        for _ in range(32):
            h = _user32.FindWindowExW(None, h or None, class_name, None)
            if not h:
                break
            if not _user32.IsWindowVisible(h):
                continue
            r = wintypes.RECT()
            if _user32.GetWindowRect(h, ctypes.byref(r)) and r.right > r.left and r.bottom > r.top:
                bars.append(
                    _NativeTaskbarWindow(
                        hwnd=h,
                        rect=Rect(r.left, r.top, r.right - r.left, r.bottom - r.top),
                        is_primary_class=is_primary_class,
                    )
                )

    @staticmethod
    def _get_all_screens() -> List[_ScreenInfo]:
        screens: List[_ScreenInfo] = []

        def mon_cb(h_mon: int, hdc: int, lprc: ctypes.POINTER(wintypes.RECT), lparam: int) -> bool:
            mi = _MONITORINFOEXW()
            mi.cbSize = ctypes.sizeof(_MONITORINFOEXW)
            if _user32.GetMonitorInfoW(h_mon, ctypes.byref(mi)):
                rm = mi.rcMonitor
                rw = mi.rcWork
                bounds = Rect(rm.left, rm.top, rm.right - rm.left, rm.bottom - rm.top)
                work = Rect(rw.left, rw.top, rw.right - rw.left, rw.bottom - rw.top)
                is_primary = bool(mi.dwFlags & MONITORINFOF_PRIMARY)
                screens.append(_ScreenInfo(mi.szDevice, is_primary, bounds, work))
            return True

        cb = _MONITORENUM_PROC(mon_cb)
        _user32.EnumDisplayMonitors(None, None, cb, 0)
        return screens

    @classmethod
    def _match_taskbar_to_screen(
        cls, scr: _ScreenInfo, bars: List[_NativeTaskbarWindow]
    ) -> Optional[_NativeTaskbarWindow]:
        matched = cls._match_taskbar_candidate(scr, bars, True)
        if matched is not None:
            return matched
        return cls._match_taskbar_candidate(scr, bars, False)

    @staticmethod
    def _match_taskbar_candidate(
        scr: _ScreenInfo, bars: List[_NativeTaskbarWindow], require_matching_primary_class: bool
    ) -> Optional[_NativeTaskbarWindow]:
        best: Optional[_NativeTaskbarWindow] = None
        best_area = 0
        for b in bars:
            if require_matching_primary_class and b.is_primary_class != scr.is_primary:
                continue
            cx = b.rect.left + b.rect.width // 2
            cy = b.rect.top + b.rect.height // 2
            if scr.bounds.contains(cx, cy):
                return b
            inter = scr.bounds.intersect(b.rect)
            area = inter.width * inter.height
            if area > best_area:
                best_area = area
                best = b
        return best

    @staticmethod
    def _derive_taskbar_from_working_area(scr: _ScreenInfo) -> Rect:
        b = scr.bounds
        w = scr.working_area
        if w == b:
            return Rect()
        if w.bottom < b.bottom:
            return Rect(b.left, w.bottom, b.width, b.bottom - w.bottom)
        if w.top > b.top:
            return Rect(b.left, b.top, b.width, w.top - b.top)
        if w.right < b.right:
            return Rect(w.right, b.top, b.right - w.right, b.height)
        if w.left > b.left:
            return Rect(b.left, b.top, w.left - b.left, b.height)
        return Rect()

    @staticmethod
    def _query_monitor_dpi_scale(monitor_bounds: Rect, tb_rect: Rect) -> float:
        if _shcore is not None:
            try:
                pt = wintypes.POINT(
                    monitor_bounds.left + monitor_bounds.width // 2,
                    monitor_bounds.top + monitor_bounds.height // 2,
                )
                h_mon = _user32.MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST)
                if h_mon:
                    dpi_x = wintypes.UINT(0)
                    dpi_y = wintypes.UINT(0)
                    if _shcore.GetDpiForMonitor(h_mon, MDT_EFFECTIVE_DPI, ctypes.byref(dpi_x), ctypes.byref(dpi_y)) == 0:
                        if dpi_x.value >= 96:
                            return dpi_x.value / 96.0
            except Exception:
                pass

        fallback = tb_rect.height / 48.0
        return fallback if fallback >= 1.0 else 1.0

    @staticmethod
    def get_window_class_name_safe(hwnd: int) -> str:
        buf = ctypes.create_unicode_buffer(128)
        length = _user32.GetClassNameW(hwnd, buf, 128)
        return buf.value[:length] if length > 0 else ""

    @staticmethod
    def _clamp(value: int, min_v: int, max_v: int) -> int:
        if value < min_v:
            return min_v
        if value > max_v:
            return max_v
        return value
