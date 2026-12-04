from __future__ import annotations

import ctypes
import os
import sys
import time
import traceback
from ctypes import wintypes

_ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

from py import __version__
from py.config_store import ConfigStore
from py.hid_battery_reader import HidBatteryReader
from py.led_alert_controller import KeyboardLedAlertController
from py.taskbar_widget import TaskbarWidget
from py.updater import check_latest_release, download_and_apply_update

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
_user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL

_user32.SetProcessDPIAware.argtypes = []
_user32.SetProcessDPIAware.restype = wintypes.BOOL

_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateMutexW.restype = wintypes.HANDLE

_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL

ERROR_ALREADY_EXISTS = 183


def _enable_dpi_awareness() -> None:
    dpi_set = False
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        dpi_set = bool(_user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)))
    except Exception:
        dpi_set = False

    if not dpi_set:
        try:
            _user32.SetProcessDPIAware()
        except Exception:
            pass


def _has_arg(args: list[str], flag: str) -> bool:
    target = flag.lower()
    return any(a.lower() == target for a in args)


def _run_led_cli(stage: str | None) -> int:
    reader = HidBatteryReader()
    reader.read_devices()
    kbd_path = reader.get_keyboard_interface_path()
    controller = KeyboardLedAlertController()
    if not stage:
        ok = controller.run_hardware_preview_test(kbd_path, print)
    else:
        ok = controller.run_hardware_test_stage(stage, kbd_path, print)
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if _has_arg(args, "--version"):
        print(f"Attack Shark Battery Monitor {__version__}")
        return 0

    if _has_arg(args, "--check-update"):
        release, err = check_latest_release()
        if err:
            print(err)
            return 1
        if release is not None:
            print(f"Nova versão disponível: v{release.version} (atual: v{__version__}) -> {release.html_url}")
        else:
            print(f"Você já está na versão mais recente (v{__version__}).")
        return 0

    if _has_arg(args, "--update"):
        release, err = check_latest_release()
        if err:
            print(err)
            return 1
        if release is None:
            print(f"Você já está na versão mais recente (v{__version__}).")
            return 0
        print(f"Baixando e aplicando v{release.version}...")
        ok, detail = download_and_apply_update(release, _ROOT_DIR)
        print(detail)
        return 0 if ok else 1

    _enable_dpi_awareness()

    if _has_arg(args, "--probe"):
        reader = HidBatteryReader()
        devices = reader.read_devices()
        for d in devices:
            bat = f"{d.battery_percent}%" if d.battery_percent is not None else "--"
            raw_hex = d.raw_hex if d.raw_hex else "-"
            print(
                f"{d.name} ({d.vendor_id:04X}:{d.product_id:04X}) | "
                f"Dongle={d.dongle_connected} | Online={d.is_online} | "
                f"Battery={bat} | Hex={raw_hex}"
            )
        return 0

    if _has_arg(args, "--test-led"):
        return _run_led_cli(None)
    if _has_arg(args, "--led-yellow"):
        return _run_led_cli("yellow")
    if _has_arg(args, "--led-red"):
        return _run_led_cli("red")
    if _has_arg(args, "--led-restore"):
        return _run_led_cli("restore")

    wait_restart = _has_arg(args, "--wait-restart")
    max_attempts = 20 if wait_restart else 1
    mutex = None
    for attempt in range(max_attempts):
        ctypes.set_last_error(0)
        mutex = _kernel32.CreateMutexW(None, False, "Local\\AttackSharkMonitor_SingleInstance")
        last_err = ctypes.get_last_error()
        if mutex and last_err == ERROR_ALREADY_EXISTS:
            _kernel32.CloseHandle(mutex)
            mutex = None
            if attempt + 1 < max_attempts:
                time.sleep(0.25)
                continue
            return 0
        break

    try:
        widget = TaskbarWidget()
        return widget.run()
    except Exception:
        ConfigStore.log_error("UnhandledException", traceback.format_exc())
        return 1
    finally:
        if mutex:
            _kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    raise SystemExit(main())
