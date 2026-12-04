from __future__ import annotations

import ctypes
import os
import queue
import threading
from ctypes import wintypes
from typing import Dict, List, Optional, Tuple

from . import __version__
from .config_store import AppConfig, ConfigStore
from .gdiplus_renderer import GdiplusSession, render_tray_hicon, render_widget_hbitmap
from .hid_battery_reader import DeviceBatteryStatus, DeviceKind, HidBatteryReader
from .led_alert_controller import KeyboardLedAlertController
from .taskbar_layout import TaskbarInfo, TaskbarLayoutEngine, XInterval
from .updater import (
    ReleaseInfo,
    check_latest_release,
    download_and_apply_update,
    spawn_restarted_instance,
)

LRESULT = ctypes.c_ssize_t

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32", use_last_error=True)
_comctl32 = ctypes.WinDLL("comctl32", use_last_error=True)

WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
WINEVENTPROC = ctypes.WINFUNCTYPE(
    None,
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.HWND,
    ctypes.c_long,
    ctypes.c_long,
    wintypes.DWORD,
    wintypes.DWORD,
)


class _WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


class _SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class _BLENDFUNCTION(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


class _TRACKMOUSEEVENT(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("hwndTrack", wintypes.HWND),
        ("dwHoverTime", wintypes.DWORD),
    ]


class _NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uTimeoutOrVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", ctypes.c_ubyte * 16),
        ("hBalloonIcon", wintypes.HICON),
    ]


class _TOOLINFOW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("hwnd", wintypes.HWND),
        ("uId", ctypes.c_size_t),
        ("rect", wintypes.RECT),
        ("hinst", wintypes.HINSTANCE),
        ("lpszText", wintypes.LPWSTR),
        ("lParam", wintypes.LPARAM),
        ("lpReserved", ctypes.c_void_p),
    ]


class _INITCOMMONCONTROLSEX(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("dwICC", wintypes.DWORD)]


_kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
_kernel32.GetModuleHandleW.restype = wintypes.HMODULE

_comctl32.InitCommonControlsEx.argtypes = [ctypes.POINTER(_INITCOMMONCONTROLSEX)]
_comctl32.InitCommonControlsEx.restype = wintypes.BOOL

_user32.RegisterClassExW.argtypes = [ctypes.POINTER(_WNDCLASSEXW)]
_user32.RegisterClassExW.restype = wintypes.ATOM

_user32.CreateWindowExW.argtypes = [
    wintypes.DWORD,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HWND,
    wintypes.HMENU,
    wintypes.HINSTANCE,
    wintypes.LPVOID,
]
_user32.CreateWindowExW.restype = wintypes.HWND

_user32.DestroyWindow.argtypes = [wintypes.HWND]
_user32.DestroyWindow.restype = wintypes.BOOL

_user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.DefWindowProcW.restype = LRESULT

_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.ShowWindow.restype = wintypes.BOOL

_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.restype = wintypes.BOOL

_user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
_user32.SetWindowPos.restype = wintypes.BOOL

_user32.SetForegroundWindow.argtypes = [wintypes.HWND]
_user32.SetForegroundWindow.restype = wintypes.BOOL

_user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetAncestor.restype = wintypes.HWND

_user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
_user32.RegisterWindowMessageW.restype = wintypes.UINT

_user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
_user32.LoadCursorW.restype = wintypes.HANDLE

_user32.SetCapture.argtypes = [wintypes.HWND]
_user32.SetCapture.restype = wintypes.HWND

_user32.ReleaseCapture.argtypes = []
_user32.ReleaseCapture.restype = wintypes.BOOL

_user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
_user32.GetCursorPos.restype = wintypes.BOOL

_user32.GetKeyState.argtypes = [ctypes.c_int]
_user32.GetKeyState.restype = ctypes.c_short

_user32.TrackMouseEvent.argtypes = [ctypes.POINTER(_TRACKMOUSEEVENT)]
_user32.TrackMouseEvent.restype = wintypes.BOOL

_user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
_user32.SetTimer.restype = ctypes.c_size_t

_user32.KillTimer.argtypes = [wintypes.HWND, ctypes.c_size_t]
_user32.KillTimer.restype = wintypes.BOOL

_user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
_user32.GetMessageW.restype = wintypes.BOOL

_user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.TranslateMessage.restype = wintypes.BOOL

_user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.DispatchMessageW.restype = LRESULT

_user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.PostMessageW.restype = wintypes.BOOL

_user32.PostQuitMessage.argtypes = [ctypes.c_int]
_user32.PostQuitMessage.restype = None

_user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.SendMessageW.restype = LRESULT

_user32.CreatePopupMenu.argtypes = []
_user32.CreatePopupMenu.restype = wintypes.HMENU

_user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
_user32.AppendMenuW.restype = wintypes.BOOL

_user32.TrackPopupMenuEx.argtypes = [
    wintypes.HMENU,
    wintypes.UINT,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HWND,
    ctypes.c_void_p,
]
_user32.TrackPopupMenuEx.restype = wintypes.BOOL

_user32.DestroyMenu.argtypes = [wintypes.HMENU]
_user32.DestroyMenu.restype = wintypes.BOOL

_user32.SetWinEventHook.argtypes = [
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HMODULE,
    WINEVENTPROC,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.DWORD,
]
_user32.SetWinEventHook.restype = wintypes.HANDLE

_user32.UnhookWinEvent.argtypes = [wintypes.HANDLE]
_user32.UnhookWinEvent.restype = wintypes.BOOL

_user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND,
    wintypes.HDC,
    ctypes.POINTER(wintypes.POINT),
    ctypes.POINTER(_SIZE),
    wintypes.HDC,
    ctypes.POINTER(wintypes.POINT),
    wintypes.COLORREF,
    ctypes.POINTER(_BLENDFUNCTION),
    wintypes.DWORD,
]
_user32.UpdateLayeredWindow.restype = wintypes.BOOL

_user32.GetDC.argtypes = [wintypes.HWND]
_user32.GetDC.restype = wintypes.HDC

_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_user32.ReleaseDC.restype = ctypes.c_int

_user32.DestroyIcon.argtypes = [wintypes.HICON]
_user32.DestroyIcon.restype = wintypes.BOOL

_user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
_user32.MessageBoxW.restype = ctypes.c_int

_gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi32.CreateCompatibleDC.restype = wintypes.HDC

_gdi32.DeleteDC.argtypes = [wintypes.HDC]
_gdi32.DeleteDC.restype = wintypes.BOOL

_gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi32.SelectObject.restype = wintypes.HGDIOBJ

_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi32.DeleteObject.restype = wintypes.BOOL

_gdi32.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
_gdi32.GetDeviceCaps.restype = ctypes.c_int

_shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(_NOTIFYICONDATAW)]
_shell32.Shell_NotifyIconW.restype = wintypes.BOOL

# Window & message constants
WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
CW_USEDEFAULT = -2147483648

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4

HWND_TOPMOST = wintypes.HWND(-1)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
ULW_ALPHA = 0x02

WM_NULL = 0x0000
WM_DESTROY = 0x0002
WM_ACTIVATE = 0x0006
WM_CLOSE = 0x0010
WM_SETTINGCHANGE = 0x001A
WM_DISPLAYCHANGE = 0x007E
WM_TIMER = 0x0113
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_CAPTURECHANGED = 0x0215
WM_POWERBROADCAST = 0x0218
WM_MOUSELEAVE = 0x02A3
WM_USER = 0x0400

WA_INACTIVE = 0
PBT_APMRESUMEAUTOMATIC = 0x0012
PBT_APMRESUMESUSPEND = 0x0007
GA_ROOT = 2
VK_SHIFT = 0x10
IDC_ARROW = ctypes.c_void_p(32512)
TME_LEAVE = 0x00000002
LOGPIXELSX = 88

EVENT_SYSTEM_FOREGROUND = 0x0003
WINEVENT_OUTOFCONTEXT = 0x0000
WINEVENT_SKIPOWNPROCESS = 0x0002

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
MF_GRAYED = 0x00000001
MF_CHECKED = 0x00000008
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080

TTF_SUBCLASS = 0x0010
TTM_ADDTOOLW = WM_USER + 50
TTM_UPDATETIPTEXTW = WM_USER + 57
TTM_NEWTOOLRECTW = WM_USER + 52
TTM_SETMAXTIPWIDTH = WM_USER + 24
TTM_SETDELAYTIME = WM_USER + 3
TTDT_INITIAL = 3
TTDT_RESHOW = 1

WM_TRAYICON = WM_USER + 1
WM_POLL_DONE = WM_USER + 2
WM_COLOR_DONE = WM_USER + 3
WM_LAYOUT_DONE = WM_USER + 4
WM_UPDATE_CHECK_DONE = WM_USER + 5
WM_UPDATE_APPLY_DONE = WM_USER + 6

TIMER_POLL_ID = 1
TIMER_MAINT_ID = 2
TIMER_UPDATE_ID = 3

UPDATE_INITIAL_DELAY_MS = 10000
UPDATE_INTERVAL_MS = 6 * 3600 * 1000

MB_OK = 0x00000000
MB_YESNO = 0x00000004
MB_ICONWARNING = 0x00000030
MB_ICONINFORMATION = 0x00000040
MB_ICONQUESTION = 0x00000020
IDYES = 6

MENU_REFRESH = 101
MENU_LOCK = 102
MENU_AVOID_OVERLAP = 103
MENU_LED_ALERT = 104
MENU_EXIT = 105
MENU_CHECK_UPDATE = 106


class _LayoutCheckResult:
    def __init__(
        self, target: Optional[TaskbarInfo], obstacles: Optional[List[XInterval]], has_valid_obstacles: bool
    ) -> None:
        self.target = target
        self.obstacles = obstacles
        self.has_valid_obstacles = has_valid_obstacles


class TaskbarWidget:
    BASE_LOGICAL_WIDTH = 154
    BASE_LOGICAL_HEIGHT = 46

    def __init__(self) -> None:
        self._gdip = GdiplusSession()
        self._reader = HidBatteryReader()
        self._config = ConfigStore.load()
        self._led_controller = KeyboardLedAlertController()
        self._config_lock = threading.Lock()
        self._is_dark_mode = ConfigStore.is_system_dark_mode()
        self._dpi_scale = self._get_system_dpi_scale()

        self._width = self._scale_px(self.BASE_LOGICAL_WIDTH)
        self._height = self._scale_px(self.BASE_LOGICAL_HEIGHT)
        self._left = 0
        self._top = 0

        self._statuses: List[DeviceBatteryStatus] = []
        self._is_hovered = False
        self._is_dragging = False
        self._drag_grab_ratio = 0.5
        self._poll_in_flight = False
        self._poll_lock = threading.Lock()
        self._layout_in_flight = False
        self._layout_lock = threading.Lock()
        self._hidden_for_fullscreen = False
        self._visible = False
        self._menu_visible = False
        self._maintenance_tick_count = 0
        self._consecutive_overlap_ticks = 0
        self._initial_layout_pending = True
        self._force_color_refresh = False

        self._last_render_sig = ""
        self._last_tray_sig = ""
        self._last_tooltip_text = ""
        self._last_tray_text = ""
        self._normal_rgb: Tuple[int, int, int] = (0, 229, 255)

        self._current_taskbar: Optional[TaskbarInfo] = None
        self._cached_obstacles: List[XInterval] = []
        self._drag_taskbars: Optional[List[TaskbarInfo]] = None
        self._drag_obstacles_by_device: Optional[Dict[str, Optional[List[XInterval]]]] = None

        self._poll_queue: queue.Queue[List[DeviceBatteryStatus]] = queue.Queue()
        self._color_queue: queue.Queue[Tuple[int, int, int]] = queue.Queue()
        self._layout_queue: queue.Queue[_LayoutCheckResult] = queue.Queue()
        self._update_queue: queue.Queue[Tuple[bool, Optional[ReleaseInfo], Optional[str]]] = queue.Queue()
        self._apply_queue: queue.Queue[Tuple[bool, str]] = queue.Queue()

        self._available_release: Optional[ReleaseInfo] = None
        self._update_in_flight = False
        self._update_lock = threading.Lock()
        self._update_initial_timer_pending = True
        self._app_root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self._script_path = os.path.join(self._app_root_dir, "attack_shark_monitor.pyw")

        self._hwnd: int = 0
        self._tooltip_hwnd: int = 0
        self._tray_hicon: int = 0
        self._tray_added: bool = False
        self._fg_hook: int = 0
        self._wm_taskbar_created = _user32.RegisterWindowMessageW("TaskbarCreated")

        self._kbd_status_text = "X68 Pro HE: --"
        self._mouse_status_text = "X3 Pro: --"

        # Keep strong references to ctypes callbacks so GC never frees them
        self._wnd_proc_cb = WNDPROC(self._wnd_proc)
        self._fg_hook_cb = WINEVENTPROC(self._on_foreground_win_event)

    def run(self) -> int:
        try:
            icc = _INITCOMMONCONTROLSEX(ctypes.sizeof(_INITCOMMONCONTROLSEX), 0x0000FFFF)
            _comctl32.InitCommonControlsEx(ctypes.byref(icc))

            h_inst = _kernel32.GetModuleHandleW(None)
            cls_name = "AttackSharkBatteryMonitorWnd"

            wc = _WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
            wc.style = 0
            wc.lpfnWndProc = self._wnd_proc_cb
            wc.hInstance = h_inst
            wc.hCursor = _user32.LoadCursorW(None, IDC_ARROW)
            wc.lpszClassName = cls_name
            _user32.RegisterClassExW(ctypes.byref(wc))

            self._position_on_taskbar(False)
            self._update_status_strings()

            ex_style = WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TOPMOST | WS_EX_NOACTIVATE
            self._hwnd = _user32.CreateWindowExW(
                ex_style,
                cls_name,
                "Attack Shark Battery Monitor",
                WS_POPUP,
                self._left,
                self._top,
                self._width,
                self._height,
                None,
                None,
                h_inst,
                None,
            )
            if not self._hwnd:
                raise RuntimeError(f"CreateWindowExW failed: {ctypes.get_last_error()}")

            self._init_tooltip()
            self._init_tray_icon()

            self._visible = True
            _user32.ShowWindow(self._hwnd, SW_SHOWNOACTIVATE)
            self._render_layered_bitmap(True)

            self._fg_hook = _user32.SetWinEventHook(
                EVENT_SYSTEM_FOREGROUND,
                EVENT_SYSTEM_FOREGROUND,
                None,
                self._fg_hook_cb,
                0,
                0,
                WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS,
            )

            _user32.SetTimer(self._hwnd, TIMER_POLL_ID, self._config.poll_seconds * 1000, None)
            _user32.SetTimer(self._hwnd, TIMER_MAINT_ID, 250, None)
            _user32.SetTimer(self._hwnd, TIMER_UPDATE_ID, UPDATE_INITIAL_DELAY_MS, None)

            self._trigger_async_poll()
            self._trigger_background_layout_check()

            msg = wintypes.MSG()
            while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                _user32.TranslateMessage(ctypes.byref(msg))
                _user32.DispatchMessageW(ctypes.byref(msg))

            return int(msg.wParam)
        finally:
            self._cleanup()

    def _cleanup(self) -> None:
        if self._fg_hook:
            _user32.UnhookWinEvent(self._fg_hook)
            self._fg_hook = 0
        if self._hwnd:
            _user32.KillTimer(self._hwnd, TIMER_POLL_ID)
            _user32.KillTimer(self._hwnd, TIMER_MAINT_ID)
            _user32.KillTimer(self._hwnd, TIMER_UPDATE_ID)
        if self._tray_added and self._hwnd:
            nid = _NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
            nid.hWnd = self._hwnd
            nid.uID = 1
            _shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            self._tray_added = False
        if self._tray_hicon:
            _user32.DestroyIcon(self._tray_hicon)
            self._tray_hicon = 0
        if self._tooltip_hwnd:
            _user32.DestroyWindow(self._tooltip_hwnd)
            self._tooltip_hwnd = 0
        self._gdip.close()

    def _init_tooltip(self) -> None:
        h_inst = _kernel32.GetModuleHandleW(None)
        self._tooltip_hwnd = _user32.CreateWindowExW(
            WS_EX_TOPMOST,
            "tooltips_class32",
            None,
            WS_POPUP,
            CW_USEDEFAULT,
            CW_USEDEFAULT,
            CW_USEDEFAULT,
            CW_USEDEFAULT,
            self._hwnd,
            None,
            h_inst,
            None,
        )
        if not self._tooltip_hwnd:
            return

        _user32.SendMessageW(self._tooltip_hwnd, TTM_SETMAXTIPWIDTH, 0, 400)
        _user32.SendMessageW(self._tooltip_hwnd, TTM_SETDELAYTIME, TTDT_INITIAL, 300)
        _user32.SendMessageW(self._tooltip_hwnd, TTM_SETDELAYTIME, TTDT_RESHOW, 150)

        ti = _TOOLINFOW()
        ti.cbSize = ctypes.sizeof(_TOOLINFOW)
        ti.uFlags = TTF_SUBCLASS
        ti.hwnd = self._hwnd
        ti.uId = 0
        ti.rect = wintypes.RECT(0, 0, self._width, self._height)
        ti.lpszText = self._last_tooltip_text or ""
        _user32.SendMessageW(self._tooltip_hwnd, TTM_ADDTOOLW, 0, ctypes.addressof(ti))

    def _sync_tooltip_rect(self) -> None:
        if not self._tooltip_hwnd or not self._hwnd:
            return
        ti = _TOOLINFOW()
        ti.cbSize = ctypes.sizeof(_TOOLINFOW)
        ti.hwnd = self._hwnd
        ti.uId = 0
        ti.rect = wintypes.RECT(0, 0, self._width, self._height)
        _user32.SendMessageW(self._tooltip_hwnd, TTM_NEWTOOLRECTW, 0, ctypes.addressof(ti))

    def _sync_tooltip_text(self, text: str) -> None:
        if not self._tooltip_hwnd or not self._hwnd:
            return
        ti = _TOOLINFOW()
        ti.cbSize = ctypes.sizeof(_TOOLINFOW)
        ti.hwnd = self._hwnd
        ti.uId = 0
        ti.lpszText = text
        _user32.SendMessageW(self._tooltip_hwnd, TTM_UPDATETIPTEXTW, 0, ctypes.addressof(ti))

    def _init_tray_icon(self) -> None:
        self._update_tray_icon_bitmap(add_mode=True)

    def _update_tray_icon_bitmap(self, add_mode: bool = False) -> None:
        if not self._hwnd:
            return

        kbd = self._statuses[0] if len(self._statuses) > 0 else None
        mouse = self._statuses[1] if len(self._statuses) > 1 else None
        tray_sig = f"{self._build_device_sig(kbd)}|{self._build_device_sig(mouse)}|{self._normal_rgb}"

        if not add_mode and tray_sig == self._last_tray_sig:
            return
        self._last_tray_sig = tray_sig

        new_hicon = render_tray_hicon(kbd, mouse, self._normal_rgb)
        if not new_hicon:
            return

        old_hicon = self._tray_hicon
        self._tray_hicon = new_hicon

        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = new_hicon
        nid.szTip = (self._last_tray_text or "Attack Shark Battery Monitor")[:127]

        cmd = NIM_ADD if (add_mode or not self._tray_added) else NIM_MODIFY
        if _shell32.Shell_NotifyIconW(cmd, ctypes.byref(nid)):
            self._tray_added = True

        if old_hicon:
            _user32.DestroyIcon(old_hicon)

    def _update_tray_tip_only(self, tip: str) -> None:
        if not self._hwnd or not self._tray_added:
            return
        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = NIF_TIP
        nid.szTip = tip[:127]
        _shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def _wnd_proc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if self._wm_taskbar_created and msg == self._wm_taskbar_created:
            self._tray_added = False
            self._update_tray_icon_bitmap(add_mode=True)
            if not self._is_dragging:
                self._trigger_background_layout_check()
            return 0

        if msg == WM_TIMER:
            if wparam == TIMER_POLL_ID:
                self._trigger_async_poll()
            elif wparam == TIMER_MAINT_ID:
                self._on_maintenance_tick()
            elif wparam == TIMER_UPDATE_ID:
                if self._update_initial_timer_pending:
                    self._update_initial_timer_pending = False
                    _user32.SetTimer(self._hwnd, TIMER_UPDATE_ID, UPDATE_INTERVAL_MS, None)
                self._trigger_update_check(manual=False)
            return 0

        if msg == WM_POLL_DONE:
            while not self._poll_queue.empty():
                next_statuses = self._poll_queue.get_nowait()
                self._apply_polled_statuses(next_statuses)
            return 0

        if msg == WM_COLOR_DONE:
            while not self._color_queue.empty():
                next_rgb = self._color_queue.get_nowait()
                self._apply_normal_bar_color(next_rgb)
            return 0

        if msg == WM_LAYOUT_DONE:
            while not self._layout_queue.empty():
                res = self._layout_queue.get_nowait()
                self._apply_background_layout_check(res)
            return 0

        if msg == WM_UPDATE_CHECK_DONE:
            while not self._update_queue.empty():
                manual, release, err = self._update_queue.get_nowait()
                self._handle_update_check_done(manual, release, err)
            return 0

        if msg == WM_UPDATE_APPLY_DONE:
            while not self._apply_queue.empty():
                ok, detail = self._apply_queue.get_nowait()
                self._handle_update_apply_done(ok, detail)
            return 0

        if msg == WM_MOUSEMOVE:
            self._on_mouse_move()
            return 0

        if msg == WM_MOUSELEAVE:
            if not self._is_dragging and self._is_hovered:
                self._is_hovered = False
                self._render_layered_bitmap(False)
            return 0

        if msg == WM_LBUTTONDOWN:
            x = ctypes.c_short(lparam & 0xFFFF).value
            self._on_left_button_down(x)
            return 0

        if msg == WM_LBUTTONUP:
            if self._is_dragging:
                self._finish_drag(True)
            return 0

        if msg == WM_CAPTURECHANGED:
            if self._is_dragging:
                self._finish_drag(True)
            return 0

        if msg == WM_RBUTTONUP:
            pt = wintypes.POINT()
            _user32.GetCursorPos(ctypes.byref(pt))
            self._show_context_menu(pt.x, pt.y)
            return 0

        if msg == WM_TRAYICON:
            ev = lparam & 0xFFFF
            if ev == WM_LBUTTONUP:
                self._force_color_refresh = True
                self._trigger_async_poll()
                if not self._hidden_for_fullscreen:
                    self._set_visible(True)
                    _user32.SetWindowPos(
                        self._hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
                    )
            elif ev == WM_RBUTTONUP:
                pt = wintypes.POINT()
                _user32.GetCursorPos(ctypes.byref(pt))
                self._show_context_menu(pt.x, pt.y)
            return 0

        if msg == WM_SETTINGCHANGE:
            self._refresh_system_theme()
            return 0

        if msg == WM_DISPLAYCHANGE:
            if not self._is_dragging:
                self._trigger_background_layout_check()
            return 0

        if msg == WM_POWERBROADCAST:
            if wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
                self._refresh_system_theme()
                self._trigger_async_poll()
                if not self._is_dragging:
                    self._trigger_background_layout_check()
            return 0

        if msg == WM_ACTIVATE:
            state = wparam & 0xFFFF
            if state == WA_INACTIVE and self._is_taskbar_window(lparam):
                self._restore_topmost_if_needed()
            return 0

        if msg == WM_CLOSE:
            _user32.DestroyWindow(hwnd)
            return 0

        if msg == WM_DESTROY:
            _user32.PostQuitMessage(0)
            return 0

        return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _on_foreground_win_event(
        self,
        h_hook: int,
        event_type: int,
        hwnd: int,
        id_object: int,
        id_child: int,
        dw_event_thread: int,
        dwms_event_time: int,
    ) -> None:
        if event_type == EVENT_SYSTEM_FOREGROUND:
            if self._sync_fullscreen_visibility():
                return
            if self._is_taskbar_window(hwnd):
                self._restore_topmost_if_needed()

    def _is_taskbar_window(self, hwnd: int) -> bool:
        if not hwnd or self._current_taskbar is None or not self._current_taskbar.taskbar_hwnd:
            return False
        tb_hwnd = self._current_taskbar.taskbar_hwnd
        if hwnd == tb_hwnd:
            return True
        return _user32.GetAncestor(hwnd, GA_ROOT) == tb_hwnd

    def _set_visible(self, show: bool) -> None:
        if not self._hwnd:
            return
        self._visible = show
        _user32.ShowWindow(self._hwnd, SW_SHOWNOACTIVATE if show else SW_HIDE)

    def _restore_topmost_if_needed(self) -> None:
        if not self._hwnd or not self._visible or self._hidden_for_fullscreen or self._menu_visible:
            return
        _user32.SetWindowPos(self._hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def _show_context_menu(self, screen_x: int, screen_y: int) -> None:
        menu = _user32.CreatePopupMenu()
        if not menu:
            return

        self._menu_visible = True
        try:
            _user32.AppendMenuW(menu, MF_STRING | MF_GRAYED, 0, self._kbd_status_text)
            _user32.AppendMenuW(menu, MF_STRING | MF_GRAYED, 0, self._mouse_status_text)
            _user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            _user32.AppendMenuW(menu, MF_STRING, MENU_REFRESH, "Atualizar agora")
            _user32.AppendMenuW(
                menu, MF_STRING | (MF_CHECKED if self._config.locked else 0), MENU_LOCK, "Travar posição"
            )
            _user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if self._config.avoid_overlap else 0),
                MENU_AVOID_OVERLAP,
                "Evitar sobreposição",
            )
            _user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if self._config.battery_led_alert else 0),
                MENU_LED_ALERT,
                "Alerta LED de bateria",
            )
            update_label = (
                f"Atualizar para v{self._available_release.version}..."
                if self._available_release is not None
                else "Verificar atualizações..."
            )
            _user32.AppendMenuW(menu, MF_STRING, MENU_CHECK_UPDATE, update_label)
            _user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            _user32.AppendMenuW(menu, MF_STRING, MENU_EXIT, "Sair")

            _user32.SetForegroundWindow(self._hwnd)
            cmd = _user32.TrackPopupMenuEx(
                menu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY, screen_x, screen_y, self._hwnd, None
            )
            _user32.PostMessageW(self._hwnd, WM_NULL, 0, 0)

            if cmd == MENU_REFRESH:
                self._force_color_refresh = True
                self._trigger_async_poll()
            elif cmd == MENU_LOCK:
                self._config.locked = not self._config.locked
                self._save_config_safe()
            elif cmd == MENU_AVOID_OVERLAP:
                self._config.avoid_overlap = not self._config.avoid_overlap
                self._save_config_safe()
                self._position_on_taskbar(True)
            elif cmd == MENU_LED_ALERT:
                self._config.battery_led_alert = not self._config.battery_led_alert
                self._save_config_safe()
                self._trigger_async_poll()
            elif cmd == MENU_CHECK_UPDATE:
                if self._available_release is not None:
                    self._prompt_install_update(self._available_release)
                else:
                    self._trigger_update_check(manual=True)
            elif cmd == MENU_EXIT:
                _user32.DestroyWindow(self._hwnd)
        finally:
            self._menu_visible = False
            _user32.DestroyMenu(menu)
            self._restore_topmost_if_needed()

    def _on_left_button_down(self, local_x: int) -> None:
        shift_held = (_user32.GetKeyState(VK_SHIFT) & 0x8000) != 0
        if self._config.locked and not shift_held:
            return

        self._is_dragging = True
        self._drag_grab_ratio = max(0.0, min(1.0, float(local_x) / max(1, self._width)))
        self._drag_taskbars = TaskbarLayoutEngine.get_all_taskbars()
        self._drag_obstacles_by_device = {}
        if self._config.avoid_overlap and self._current_taskbar is not None and self._current_taskbar.device_name:
            self._drag_obstacles_by_device[self._current_taskbar.device_name.lower()] = self._cached_obstacles
        _user32.SetCapture(self._hwnd)
        self._render_layered_bitmap(False)

    def _on_mouse_move(self) -> None:
        if not self._is_hovered and not self._is_dragging:
            self._is_hovered = True
            tme = _TRACKMOUSEEVENT(ctypes.sizeof(_TRACKMOUSEEVENT), TME_LEAVE, self._hwnd, 0)
            _user32.TrackMouseEvent(ctypes.byref(tme))
            self._render_layered_bitmap(False)

        if not self._is_dragging:
            return

        cursor = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(cursor))
        target = TaskbarLayoutEngine.find_taskbar_for_point(self._drag_taskbars, cursor.x, cursor.y)
        if target is None:
            return

        self._current_taskbar = target
        scaled, target_w, target_h = self._update_scale_and_size(target)
        desired_left = cursor.x - round(self._drag_grab_ratio * target_w)
        safe_left = self._resolve_target_left(target, target_w, desired_left, self._get_or_fetch_drag_obstacles(target))
        target_top = target.taskbar_rect.top + (target.taskbar_rect.height - target_h) // 2
        self._move_atomically(safe_left, target_top, target_w, target_h, scaled)

    def _finish_drag(self, save_position: bool) -> None:
        if not self._is_dragging:
            return

        self._is_dragging = False
        _user32.ReleaseCapture()
        self._consecutive_overlap_ticks = 0

        if save_position and self._current_taskbar is not None:
            self._config.monitor_device_name = self._current_taskbar.device_name
            self._config.offset_from_right = max(
                0, self._current_taskbar.anchor_right - (self._left + self._width)
            )
            obs = self._get_cached_drag_obstacles(self._current_taskbar.device_name)
            if obs is not None:
                self._cached_obstacles = obs
            self._save_config_safe()

        self._drag_taskbars = None
        self._drag_obstacles_by_device = None

        pt = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(pt))
        self._is_hovered = (
            self._visible
            and self._left <= pt.x < self._left + self._width
            and self._top <= pt.y < self._top + self._height
        )
        self._render_layered_bitmap(False)

    def _get_cached_drag_obstacles(self, device_name: str) -> Optional[List[XInterval]]:
        if self._drag_obstacles_by_device is None or not device_name:
            return None
        return self._drag_obstacles_by_device.get(device_name.lower())

    def _get_or_fetch_drag_obstacles(self, target: TaskbarInfo) -> Optional[List[XInterval]]:
        if not self._config.avoid_overlap or self._drag_obstacles_by_device is None or not target.device_name:
            return None
        key = target.device_name.lower()
        if key in self._drag_obstacles_by_device:
            return self._drag_obstacles_by_device[key]

        ok, fetched = TaskbarLayoutEngine.try_get_obstacles(target, self._hwnd)
        if ok:
            self._drag_obstacles_by_device[key] = fetched
            return fetched

        self._drag_obstacles_by_device[key] = None
        return None

    def _save_config_safe(self) -> None:
        with self._config_lock:
            ConfigStore.save(self._config)

    def _trigger_update_check(self, manual: bool) -> None:
        with self._update_lock:
            if self._update_in_flight:
                return
            self._update_in_flight = True

        t = threading.Thread(target=self._update_check_worker, args=(manual,), daemon=True)
        t.start()

    def _update_check_worker(self, manual: bool) -> None:
        try:
            release, err = check_latest_release()
            if self._hwnd:
                self._update_queue.put((manual, release, err))
                _user32.PostMessageW(self._hwnd, WM_UPDATE_CHECK_DONE, 0, 0)
        except Exception as exc:
            if self._hwnd:
                self._update_queue.put((manual, None, str(exc)))
                _user32.PostMessageW(self._hwnd, WM_UPDATE_CHECK_DONE, 0, 0)
        finally:
            with self._update_lock:
                self._update_in_flight = False

    def _handle_update_check_done(
        self, manual: bool, release: Optional[ReleaseInfo], err: Optional[str]
    ) -> None:
        if release is not None:
            self._available_release = release
            self._update_status_strings()
            if manual:
                self._prompt_install_update(release)
            return

        if not manual:
            return

        if err:
            _user32.MessageBoxW(
                None,
                f"Não foi possível verificar atualizações:\n\n{err}",
                "Attack Shark Battery Monitor",
                MB_OK | MB_ICONWARNING,
            )
        else:
            _user32.MessageBoxW(
                None,
                f"Você já está usando a versão mais recente (v{__version__}).",
                "Attack Shark Battery Monitor",
                MB_OK | MB_ICONINFORMATION,
            )

    def _prompt_install_update(self, release: ReleaseInfo) -> None:
        msg = (
            f"Nova versão disponível no GitHub!\n\n"
            f"Versão atual: v{__version__}\n"
            f"Nova versão: v{release.version}\n\n"
            f"Deseja baixar, atualizar os arquivos e reiniciar o aplicativo agora?"
        )
        ans = _user32.MessageBoxW(
            None,
            msg,
            "Atualização disponível — Attack Shark Monitor",
            MB_YESNO | MB_ICONQUESTION,
        )
        if ans == IDYES:
            self._trigger_apply_update(release)

    def _trigger_apply_update(self, release: ReleaseInfo) -> None:
        with self._update_lock:
            if self._update_in_flight:
                return
            self._update_in_flight = True

        t = threading.Thread(target=self._update_apply_worker, args=(release,), daemon=True)
        t.start()

    def _update_apply_worker(self, release: ReleaseInfo) -> None:
        try:
            ok, detail = download_and_apply_update(release, self._app_root_dir)
            if self._hwnd:
                self._apply_queue.put((ok, detail))
                _user32.PostMessageW(self._hwnd, WM_UPDATE_APPLY_DONE, 0, 0)
        except Exception as exc:
            if self._hwnd:
                self._apply_queue.put((False, str(exc)))
                _user32.PostMessageW(self._hwnd, WM_UPDATE_APPLY_DONE, 0, 0)
        finally:
            with self._update_lock:
                self._update_in_flight = False

    def _handle_update_apply_done(self, ok: bool, detail: str) -> None:
        if ok:
            try:
                spawn_restarted_instance(self._script_path)
            except Exception as exc:
                _user32.MessageBoxW(
                    None,
                    f"Arquivos atualizados, mas não foi possível reiniciar automaticamente:\n\n{exc}",
                    "Attack Shark Battery Monitor",
                    MB_OK | MB_ICONWARNING,
                )
                return
            _user32.DestroyWindow(self._hwnd)
        else:
            _user32.MessageBoxW(
                None,
                f"Não foi possível aplicar a atualização:\n\n{detail}",
                "Attack Shark Battery Monitor",
                MB_OK | MB_ICONWARNING,
            )

    def _trigger_async_poll(self) -> None:
        with self._poll_lock:
            if self._poll_in_flight:
                return
            self._poll_in_flight = True

        t = threading.Thread(target=self._poll_worker, daemon=True)
        t.start()

    def _poll_worker(self) -> None:
        try:
            statuses = self._reader.read_devices()
            if self._hwnd:
                self._poll_queue.put(statuses)
                _user32.PostMessageW(self._hwnd, WM_POLL_DONE, 0, 0)

            kbd = next((s for s in statuses if s.kind == DeviceKind.KEYBOARD), None)
            kbd_path = self._reader.get_keyboard_interface_path()
            self._led_controller.update_from_status(kbd, kbd_path, self._config, self._save_config_safe)

            force_color = self._force_color_refresh
            self._force_color_refresh = False
            ok, nr, ng, nb = self._led_controller.try_get_normal_rgb_color(
                kbd, kbd_path, self._config, force_color
            )
            if ok and self._hwnd:
                self._color_queue.put((nr, ng, nb))
                _user32.PostMessageW(self._hwnd, WM_COLOR_DONE, 0, 0)
        except Exception:
            pass
        finally:
            with self._poll_lock:
                self._poll_in_flight = False

    def _apply_polled_statuses(self, statuses: List[DeviceBatteryStatus]) -> None:
        self._statuses = statuses
        self._update_status_strings()
        self._update_tray_icon_bitmap()
        self._render_layered_bitmap(False)

    def _apply_normal_bar_color(self, next_rgb: Tuple[int, int, int]) -> None:
        if next_rgb == self._normal_rgb:
            return
        self._normal_rgb = next_rgb
        self._update_tray_icon_bitmap()
        self._render_layered_bitmap(False)

    def _refresh_system_theme(self) -> None:
        dark_now = ConfigStore.is_system_dark_mode()
        if dark_now != self._is_dark_mode:
            self._is_dark_mode = dark_now
            self._render_layered_bitmap(False)

    def _sync_fullscreen_visibility(self) -> bool:
        is_fs = TaskbarLayoutEngine.is_monitor_covered_by_fullscreen(self._current_taskbar, self._hwnd)
        if is_fs:
            if not self._hidden_for_fullscreen:
                if self._is_dragging:
                    self._finish_drag(False)
                self._hidden_for_fullscreen = True
                self._set_visible(False)
            return True

        if self._hidden_for_fullscreen:
            self._hidden_for_fullscreen = False
            self._set_visible(True)
            self._render_layered_bitmap(True)
        return False

    def _on_maintenance_tick(self) -> None:
        self._maintenance_tick_count += 1
        if self._sync_fullscreen_visibility():
            return

        if not self._is_dragging and (self._maintenance_tick_count % 60) == 0:
            self._trigger_background_layout_check()

        if self._current_taskbar is not None and self._current_taskbar.taskbar_hwnd:
            need_topmost = TaskbarLayoutEngine.is_window_behind_taskbar(
                self._hwnd, self._current_taskbar.taskbar_hwnd
            )
        else:
            need_topmost = (self._maintenance_tick_count % 4) == 0

        if need_topmost:
            self._restore_topmost_if_needed()

    def _trigger_background_layout_check(self) -> None:
        with self._layout_lock:
            if self._layout_in_flight:
                return
            self._layout_in_flight = True

        req_hwnd = self._hwnd
        req_mon = self._config.monitor_device_name
        req_avoid = self._config.avoid_overlap

        t = threading.Thread(
            target=self._background_layout_worker, args=(req_hwnd, req_mon, req_avoid), daemon=True
        )
        t.start()

    def _background_layout_worker(self, own_hwnd: int, mon_name: str, avoid_overlap: bool) -> None:
        try:
            all_bars = TaskbarLayoutEngine.get_all_taskbars()
            target = TaskbarLayoutEngine.find_taskbar_by_device_name(all_bars, mon_name)
            obs: Optional[List[XInterval]] = None
            has_valid = False
            if target is not None and avoid_overlap:
                has_valid, obs = TaskbarLayoutEngine.try_get_obstacles(target, own_hwnd)

            if self._hwnd:
                self._layout_queue.put(_LayoutCheckResult(target, obs, has_valid))
                _user32.PostMessageW(self._hwnd, WM_LAYOUT_DONE, 0, 0)
        except Exception:
            pass
        finally:
            with self._layout_lock:
                self._layout_in_flight = False

    def _apply_background_layout_check(self, res: _LayoutCheckResult) -> None:
        if self._is_dragging or res.target is None:
            return

        target = res.target
        hwnd_changed = self._current_taskbar is None or target.taskbar_hwnd != self._current_taskbar.taskbar_hwnd
        bar_changed = (
            hwnd_changed
            or target.taskbar_rect != self._current_taskbar.taskbar_rect
            or target.anchor_right != self._current_taskbar.anchor_right
        )
        self._current_taskbar = target

        scaled, target_w, target_h = self._update_scale_and_size(target)
        if res.has_valid_obstacles and res.obstacles is not None:
            self._cached_obstacles = res.obstacles

        initial_pass = self._initial_layout_pending
        self._initial_layout_pending = False
        target_top = target.taskbar_rect.top + (target.taskbar_rect.height - target_h) // 2

        if self._config.avoid_overlap:
            base_left = (target.anchor_right - self._config.offset_from_right - target_w) if initial_pass else self._left
            overlapping = TaskbarLayoutEngine.has_overlap(base_left, target_w, self._cached_obstacles, 2)
            if not overlapping:
                self._consecutive_overlap_ticks = 0
                if scaled or bar_changed or self._top != target_top or self._left != base_left:
                    clamped_left = self._resolve_target_left(target, target_w, base_left, None)
                    self._move_atomically(clamped_left, target_top, target_w, target_h, scaled)
            else:
                self._consecutive_overlap_ticks += 1
                if initial_pass or self._consecutive_overlap_ticks >= 2:
                    safe_left = self._resolve_target_left(target, target_w, base_left, self._cached_obstacles)
                    self._move_atomically(safe_left, target_top, target_w, target_h, scaled)
                    self._consecutive_overlap_ticks = 0
                elif scaled or bar_changed:
                    clamped_left = self._resolve_target_left(target, target_w, self._left, None)
                    self._move_atomically(clamped_left, target_top, target_w, target_h, scaled)
        else:
            self._consecutive_overlap_ticks = 0
            if scaled or bar_changed or self._top != target_top:
                desired_left = target.anchor_right - self._config.offset_from_right - target_w
                clamped = self._resolve_target_left(target, target_w, desired_left, None)
                self._move_atomically(clamped, target_top, target_w, target_h, scaled)

        if hwnd_changed and not self._hidden_for_fullscreen and self._hwnd:
            _user32.SetWindowPos(
                self._hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
            )

    def _position_on_taskbar(self, refresh_obstacles: bool) -> None:
        all_bars = TaskbarLayoutEngine.get_all_taskbars()
        target = TaskbarLayoutEngine.find_taskbar_by_device_name(all_bars, self._config.monitor_device_name)
        if target is None:
            return

        self._current_taskbar = target
        scaled, target_w, target_h = self._update_scale_and_size(target)

        if refresh_obstacles and self._config.avoid_overlap:
            ok, fresh_obs = TaskbarLayoutEngine.try_get_obstacles(target, self._hwnd)
            if ok:
                self._cached_obstacles = fresh_obs

        desired_left = target.anchor_right - self._config.offset_from_right - target_w
        target_left = self._resolve_target_left(target, target_w, desired_left, self._cached_obstacles)
        target_top = target.taskbar_rect.top + (target.taskbar_rect.height - target_h) // 2
        self._move_atomically(target_left, target_top, target_w, target_h, scaled)

    def _move_atomically(
        self, target_left: int, target_top: int, target_w: int, target_h: int, force_render: bool
    ) -> None:
        size_changed = self._width != target_w or self._height != target_h
        pos_changed = self._left != target_left or self._top != target_top

        self._left = target_left
        self._top = target_top
        self._width = target_w
        self._height = target_h

        if not self._hwnd:
            return

        if force_render or size_changed:
            _user32.SetWindowPos(
                self._hwnd, None, target_left, target_top, target_w, target_h, SWP_NOZORDER | SWP_NOACTIVATE
            )
            self._sync_tooltip_rect()
            self._render_layered_bitmap(True)
            return

        if pos_changed:
            _user32.SetWindowPos(
                self._hwnd, None, target_left, target_top, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
            )

    def _resolve_target_left(
        self, taskbar: TaskbarInfo, widget_width: int, desired_left: int, obstacles: Optional[List[XInterval]]
    ) -> int:
        tb = taskbar.taskbar_rect
        if self._config.avoid_overlap:
            return TaskbarLayoutEngine.resolve_safe_x(
                tb.left, taskbar.anchor_right, widget_width, desired_left, obstacles, self._scale_px(4)
            )
        max_left = max(tb.left, taskbar.anchor_right - widget_width)
        return max(tb.left, min(max_left, desired_left))

    def _update_scale_and_size(self, target: Optional[TaskbarInfo]) -> Tuple[bool, int, int]:
        next_scale = target.dpi_scale if (target is not None and target.dpi_scale >= 1.0) else 1.0
        scale_changed = abs(self._dpi_scale - next_scale) > 0.01
        if scale_changed:
            self._dpi_scale = next_scale

        target_w = self._scale_px(self.BASE_LOGICAL_WIDTH)
        preferred_h = self._scale_px(self.BASE_LOGICAL_HEIGHT)
        if target is not None and 0 < target.taskbar_rect.height < preferred_h:
            target_h = target.taskbar_rect.height
        else:
            target_h = preferred_h

        return (scale_changed or self._width != target_w or self._height != target_h), target_w, target_h

    def _update_status_strings(self) -> None:
        kbd = self._statuses[0] if len(self._statuses) > 0 else None
        mouse = self._statuses[1] if len(self._statuses) > 1 else None

        self._kbd_status_text = self._format_device_line(kbd, "X68 Pro HE")
        self._mouse_status_text = self._format_device_line(mouse, "X3 Pro")

        full_tooltip = f"{self._kbd_status_text}\n{self._mouse_status_text}"
        if self._available_release is not None:
            full_tooltip += f"\nAtualização disponível: v{self._available_release.version}"
        if full_tooltip != self._last_tooltip_text:
            self._last_tooltip_text = full_tooltip
            self._sync_tooltip_text(full_tooltip)

        short_tip = f"X68: {self._format_short_pct(kbd)} | X3: {self._format_short_pct(mouse)}"
        if len(short_tip) > 63:
            short_tip = short_tip[:63]
        if short_tip != self._last_tray_text:
            self._last_tray_text = short_tip
            self._update_tray_tip_only(short_tip)

    @staticmethod
    def _format_short_pct(st: Optional[DeviceBatteryStatus]) -> str:
        if st is None or not st.dongle_connected:
            return "off"
        if st.is_online and st.battery_percent is not None:
            return f"{st.battery_percent}%"
        if st.last_known_percent is not None:
            return f"{st.last_known_percent}% (sleep)"
        return "--"

    @staticmethod
    def _format_device_line(st: Optional[DeviceBatteryStatus], default_name: str) -> str:
        if st is None:
            return f"{default_name}: --"
        if not st.dongle_connected:
            return f"{st.name}: Receptor desconectado"
        if st.is_online and st.battery_percent is not None:
            return f"{st.name}: {st.battery_percent}% (Online)"
        if st.last_known_percent is not None:
            return f"{st.name}: {st.last_known_percent}% (Standby)"
        return f"{st.name}: Em standby"

    @staticmethod
    def _build_device_sig(st: Optional[DeviceBatteryStatus]) -> str:
        if st is None:
            return "null"
        return (
            f"{'1' if st.dongle_connected else '0'}|"
            f"{'1' if st.is_online else '0'}|"
            f"{st.battery_percent if st.battery_percent is not None else '-'}|"
            f"{st.last_known_percent if st.last_known_percent is not None else '-'}"
        )

    def _render_layered_bitmap(self, force: bool) -> None:
        if not self._hwnd:
            return

        kbd = self._statuses[0] if len(self._statuses) > 0 else None
        mouse = self._statuses[1] if len(self._statuses) > 1 else None
        sig = (
            f"{self._build_device_sig(kbd)}|{self._build_device_sig(mouse)}|"
            f"{'1' if self._is_dark_mode else '0'}|{'1' if self._is_hovered else '0'}|"
            f"{'1' if self._is_dragging else '0'}|{self._width}|{self._height}|"
            f"{round(self._dpi_scale * 100)}|{self._normal_rgb}"
        )
        if not force and sig == self._last_render_sig:
            return
        self._last_render_sig = sig

        hbitmap = render_widget_hbitmap(
            self._width,
            self._height,
            self._dpi_scale,
            kbd,
            mouse,
            self._is_dark_mode,
            self._is_hovered,
            self._is_dragging,
            self._normal_rgb,
        )
        if not hbitmap:
            return

        screen_dc = _user32.GetDC(None)
        if not screen_dc:
            _gdi32.DeleteObject(hbitmap)
            return

        mem_dc = _gdi32.CreateCompatibleDC(screen_dc)
        if not mem_dc:
            _user32.ReleaseDC(None, screen_dc)
            _gdi32.DeleteObject(hbitmap)
            return

        old_bmp = 0
        try:
            old_bmp = _gdi32.SelectObject(mem_dc, hbitmap)
            sz = _SIZE(self._width, self._height)
            pt_src = wintypes.POINT(0, 0)
            pt_dst = wintypes.POINT(self._left, self._top)
            blend = _BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
            _user32.UpdateLayeredWindow(
                self._hwnd,
                screen_dc,
                ctypes.byref(pt_dst),
                ctypes.byref(sz),
                mem_dc,
                ctypes.byref(pt_src),
                0,
                ctypes.byref(blend),
                ULW_ALPHA,
            )
        finally:
            if old_bmp:
                _gdi32.SelectObject(mem_dc, old_bmp)
            _gdi32.DeleteObject(hbitmap)
            _gdi32.DeleteDC(mem_dc)
            _user32.ReleaseDC(None, screen_dc)

    def _scale_px(self, logical_px: int) -> int:
        return round(logical_px * self._dpi_scale)

    @staticmethod
    def _get_system_dpi_scale() -> float:
        try:
            dc = _user32.GetDC(None)
            if dc:
                try:
                    dpi_x = _gdi32.GetDeviceCaps(dc, LOGPIXELSX)
                    if dpi_x >= 96:
                        return dpi_x / 96.0
                finally:
                    _user32.ReleaseDC(None, dc)
        except Exception:
            pass
        return 1.0
