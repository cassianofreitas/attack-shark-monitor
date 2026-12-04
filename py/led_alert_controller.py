from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes
from enum import IntEnum
from typing import Callable, Optional, Tuple

from .config_store import AppConfig, ConfigStore
from .hid_battery_reader import DeviceBatteryStatus


class BatteryAlertTier(IntEnum):
    NONE = 0
    WARNING_YELLOW = 1
    CRITICAL_RED_BREATHING = 2


_hid = ctypes.WinDLL("hid", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]
_kernel32.CreateFileW.restype = wintypes.HANDLE

_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL

_hid.HidD_SetFeature.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_ulong]
_hid.HidD_SetFeature.restype = wintypes.BOOLEAN

_hid.HidD_GetFeature.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_ulong]
_hid.HidD_GetFeature.restype = wintypes.BOOLEAN

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3


class KeyboardLedAlertController:
    EXPECTED_DEVICE_ID = 2901

    MODE_STATIC = 1
    MODE_BREATHING = 2
    MODE_SPECTRUM = 3
    FLAG_FIXED = 7

    LIGHT_GAP_MS = 1000

    OP_GET_USB_VERSION = 0x8F
    OP_GET_LED_PARAM = 0x87
    OP_SET_LED_PARAM = 0x07
    OP_RECEIVER_STATUS = 0xF7
    OP_RECEIVER_SELECT = 0xF6
    OP_RECEIVER_RELEASE = 0xFC
    TARGET_KEYBOARD = 0x0A

    def __init__(self) -> None:
        self._current_tier: BatteryAlertTier = BatteryAlertTier.NONE
        self._initialized: bool = False
        self._verified_device_path: Optional[str] = None
        self._last_light_write_mono: float = -1e9
        self._has_cached_normal_color: bool = False
        self._cached_r: int = 0
        self._cached_g: int = 229
        self._cached_b: int = 255
        self._last_color_poll_mono: float = -1e9

    @staticmethod
    def compute_target_tier(
        current: BatteryAlertTier, battery_percent: int, alert_enabled: bool
    ) -> BatteryAlertTier:
        if not alert_enabled:
            return BatteryAlertTier.NONE

        if battery_percent < 20:
            return BatteryAlertTier.CRITICAL_RED_BREATHING

        if current == BatteryAlertTier.CRITICAL_RED_BREATHING:
            if battery_percent < 22:
                return BatteryAlertTier.CRITICAL_RED_BREATHING
            if battery_percent < 32:
                return BatteryAlertTier.WARNING_YELLOW
            return BatteryAlertTier.NONE

        if current == BatteryAlertTier.WARNING_YELLOW:
            if battery_percent < 32:
                return BatteryAlertTier.WARNING_YELLOW
            return BatteryAlertTier.NONE

        if battery_percent < 30:
            return BatteryAlertTier.WARNING_YELLOW

        return BatteryAlertTier.NONE

    @staticmethod
    def build_bit7_packet(*payload: int) -> bytes:
        buf = bytearray(65)
        for i, val in enumerate(payload[:64]):
            buf[1 + i] = val & 0xFF
        total = sum(buf[1:8])
        buf[8] = 0xFF - (total & 0xFF)
        return bytes(buf)

    @staticmethod
    def build_bit8_packet(*payload: int) -> bytes:
        buf = bytearray(65)
        for i, val in enumerate(payload[:64]):
            buf[1 + i] = val & 0xFF
        total = sum(buf[1:9])
        buf[9] = 0xFF - (total & 0xFF)
        return bytes(buf)

    @classmethod
    def build_red_breathing_packet(cls) -> bytes:
        return cls.build_bit8_packet(
            cls.OP_SET_LED_PARAM, cls.MODE_BREATHING, 1, 4, cls.FLAG_FIXED, 255, 0, 0
        )

    @classmethod
    def build_warning_yellow_packet(cls, saved_7_bytes: Optional[bytes | bytearray | list[int]]) -> bytes:
        if saved_7_bytes is None or len(saved_7_bytes) != 7:
            return cls.build_bit8_packet(
                cls.OP_SET_LED_PARAM, cls.MODE_STATIC, 2, 4, cls.FLAG_FIXED, 255, 200, 0
            )

        mode = saved_7_bytes[0]
        wire_speed = saved_7_bytes[1]
        brightness = 2 if saved_7_bytes[2] < 2 else saved_7_bytes[2]
        option_nibble = saved_7_bytes[3] & 0xF0

        if mode == 0 or mode == cls.MODE_SPECTRUM or mode == 13 or mode >= 20:
            mode = cls.MODE_STATIC
            option_nibble = 0

        return cls.build_bit8_packet(
            cls.OP_SET_LED_PARAM,
            mode,
            wire_speed,
            brightness,
            option_nibble | cls.FLAG_FIXED,
            255,
            200,
            0,
        )

    @classmethod
    def build_restore_led_param_packet(cls, saved_7_bytes: Optional[bytes | bytearray | list[int]]) -> bytes:
        if saved_7_bytes is None or len(saved_7_bytes) != 7:
            raise ValueError("saved_7_bytes must contain exactly 7 bytes.")

        return cls.build_bit8_packet(
            cls.OP_SET_LED_PARAM,
            saved_7_bytes[0],
            saved_7_bytes[1],
            saved_7_bytes[2],
            saved_7_bytes[3],
            saved_7_bytes[4],
            saved_7_bytes[5],
            saved_7_bytes[6],
        )

    @staticmethod
    def encode_led_param_hex(seven_bytes: Optional[bytes | bytearray | list[int]]) -> str:
        if seven_bytes is None or len(seven_bytes) != 7:
            return ""
        return "".join(f"{b & 0xFF:02X}" for b in seven_bytes)

    @staticmethod
    def try_decode_led_param_hex(hex_str: Optional[str]) -> Tuple[bool, Optional[bytes]]:
        if not hex_str:
            return False, None
        trimmed = hex_str.strip()
        if len(trimmed) != 14:
            return False, None
        try:
            parsed = bytes.fromhex(trimmed)
        except ValueError:
            return False, None
        if len(parsed) != 7 or parsed[0] == 0:
            return False, None
        return True, parsed

    @classmethod
    def resolve_color_from_led_param(
        cls, led_7_bytes: Optional[bytes | bytearray | list[int]]
    ) -> Tuple[int, int, int]:
        if led_7_bytes is None or len(led_7_bytes) != 7:
            return 0, 229, 255

        mode = led_7_bytes[0]
        nibble = led_7_bytes[3] & 0x0F

        if mode != 13 and nibble <= 6:
            palette = {
                0: (255, 0, 0),
                1: (255, 127, 0),
                2: (255, 255, 0),
                3: (0, 255, 0),
                4: (0, 255, 255),
                5: (0, 0, 255),
                6: (255, 0, 255),
            }
            return palette[nibble]

        raw_r = led_7_bytes[4]
        raw_g = led_7_bytes[5]
        raw_b = led_7_bytes[6]
        max_channel = max(raw_r, raw_g, raw_b)

        if nibble == cls.FLAG_FIXED:
            if raw_r == 0xFA and raw_g == 0xFA and raw_b == 0xFA:
                return 255, 255, 255
            if max_channel < 16:
                return 0, 229, 255
            return raw_r, raw_g, raw_b

        if max_channel >= 16:
            return raw_r, raw_g, raw_b

        return 0, 229, 255

    @staticmethod
    def compute_segment_fill_ratio(percent: int, segment_index: int) -> float:
        if segment_index < 0 or segment_index >= 10:
            return 0.0
        clamped = 0 if percent < 0 else (100 if percent > 100 else percent)
        ratio = (clamped - segment_index * 10) / 10.0
        if ratio <= 0.0:
            return 0.0
        if ratio >= 1.0:
            return 1.0
        return ratio

    def try_get_normal_rgb_color(
        self,
        kbd_status: Optional[DeviceBatteryStatus],
        device_path: Optional[str],
        config: Optional[AppConfig],
        force_refresh: bool,
    ) -> Tuple[bool, int, int, int]:
        if config is not None:
            ok, saved_bytes = self.try_decode_led_param_hex(config.saved_led_param)
            if ok and saved_bytes is not None:
                self._cached_r, self._cached_g, self._cached_b = self.resolve_color_from_led_param(saved_bytes)
                self._has_cached_normal_color = True
                return True, self._cached_r, self._cached_g, self._cached_b

        if (
            not force_refresh
            and self._has_cached_normal_color
            and (time.monotonic() - self._last_color_poll_mono) < 60.0
        ):
            return True, self._cached_r, self._cached_g, self._cached_b

        if kbd_status is not None and kbd_status.dongle_connected and kbd_status.is_online and device_path:
            handle = self._open_device(device_path)
            if handle and handle != INVALID_HANDLE_VALUE:
                try:
                    selected = [False]
                    if self._verify_x68_pro_he(handle, device_path, selected):
                        live_7 = self._read_original_led_param(handle, selected)
                        if live_7 is not None:
                            self._cached_r, self._cached_g, self._cached_b = self.resolve_color_from_led_param(live_7)
                            self._has_cached_normal_color = True
                            self._last_color_poll_mono = time.monotonic()
                            return True, self._cached_r, self._cached_g, self._cached_b
                finally:
                    _kernel32.CloseHandle(handle)

        return self._has_cached_normal_color, self._cached_r, self._cached_g, self._cached_b

    def update_from_status(
        self,
        kbd_status: Optional[DeviceBatteryStatus],
        device_path: Optional[str],
        config: Optional[AppConfig],
        save_config: Optional[Callable[[], None]],
    ) -> None:
        if (
            kbd_status is None
            or not kbd_status.dongle_connected
            or not kbd_status.is_online
            or kbd_status.battery_percent is None
            or not device_path
            or config is None
        ):
            return

        has_saved, saved_bytes = self.try_decode_led_param_hex(config.saved_led_param)
        effective_current = self._current_tier
        if not self._initialized and has_saved and self._current_tier == BatteryAlertTier.NONE:
            effective_current = BatteryAlertTier.WARNING_YELLOW

        target = self.compute_target_tier(
            effective_current, kbd_status.battery_percent, config.battery_led_alert
        )

        if target == BatteryAlertTier.NONE and not has_saved:
            self._current_tier = BatteryAlertTier.NONE
            self._initialized = True
            return

        if target == self._current_tier and self._initialized and (target != BatteryAlertTier.NONE or not has_saved):
            return

        if (time.monotonic() - self._last_light_write_mono) * 1000.0 < self.LIGHT_GAP_MS:
            return

        handle = self._open_device(device_path)
        if not handle or handle == INVALID_HANDLE_VALUE:
            return

        try:
            selected = [False]
            if not self._verify_x68_pro_he(handle, device_path, selected):
                return

            if target == BatteryAlertTier.NONE:
                if not has_saved or saved_bytes is None:
                    self._current_tier = BatteryAlertTier.NONE
                    self._initialized = True
                    return

                if not self._relay_send(handle, self.build_restore_led_param_packet(saved_bytes), selected):
                    return
                self._last_light_write_mono = time.monotonic()

                time.sleep(0.2)
                verify = self._relay_roundtrip(
                    handle, self.build_bit7_packet(self.OP_GET_LED_PARAM), self.OP_GET_LED_PARAM, selected
                )
                if verify is not None and verify[2] == saved_bytes[0]:
                    config.saved_led_param = ""
                    if save_config is not None:
                        save_config()
                    self._current_tier = BatteryAlertTier.NONE
                    self._initialized = True
                return

            if not has_saved or saved_bytes is None:
                current_led = self._relay_roundtrip(
                    handle, self.build_bit7_packet(self.OP_GET_LED_PARAM), self.OP_GET_LED_PARAM, selected
                )
                if current_led is None or current_led[2] == 0:
                    return
                saved_bytes = bytes(current_led[2:9])
                config.saved_led_param = self.encode_led_param_hex(saved_bytes)
                if save_config is not None:
                    save_config()

            if target == BatteryAlertTier.WARNING_YELLOW:
                pkt = self.build_warning_yellow_packet(saved_bytes)
                if not self._relay_send(handle, pkt, selected):
                    return
                self._last_light_write_mono = time.monotonic()

                time.sleep(0.2)
                verify = self._relay_roundtrip(
                    handle, self.build_bit7_packet(self.OP_GET_LED_PARAM), self.OP_GET_LED_PARAM, selected
                )
                if (
                    verify is not None
                    and verify[2] == pkt[2]
                    and verify[6] == 255
                    and verify[7] == 200
                    and verify[8] == 0
                ):
                    self._current_tier = BatteryAlertTier.WARNING_YELLOW
                    self._initialized = True
            elif target == BatteryAlertTier.CRITICAL_RED_BREATHING:
                if not self._relay_send(handle, self.build_red_breathing_packet(), selected):
                    return
                self._last_light_write_mono = time.monotonic()

                time.sleep(0.2)
                verify = self._relay_roundtrip(
                    handle, self.build_bit7_packet(self.OP_GET_LED_PARAM), self.OP_GET_LED_PARAM, selected
                )
                if verify is not None and verify[2] == self.MODE_BREATHING:
                    self._current_tier = BatteryAlertTier.CRITICAL_RED_BREATHING
                    self._initialized = True
        finally:
            _kernel32.CloseHandle(handle)

    @staticmethod
    def get_test_backup_path() -> str:
        config_dir = os.path.dirname(ConfigStore.get_config_file_path())
        return os.path.join(config_dir, "led_test_backup.txt")

    def run_hardware_preview_test(
        self, device_path: Optional[str], log: Optional[Callable[[str], None]]
    ) -> bool:
        write_log = log or (lambda msg: None)
        if not device_path:
            write_log("FAIL: X68 Pro HE HID interface path not found.")
            return False

        handle = self._open_device(device_path)
        if not handle or handle == INVALID_HANDLE_VALUE:
            write_log("FAIL: Could not open X68 Pro HE HID interface.")
            return False

        original_7: Optional[bytes] = None
        selected = [False]
        preview_passed = False
        restore_ok = False
        try:
            self._verified_device_path = None
            if not self._verify_x68_pro_he(handle, device_path, selected):
                write_log("FAIL: Device did not identify as X68 Pro HE (2901).")
                return False
            write_log("PASS: Identify confirmed X68 Pro HE (2901).")

            original_7 = self._read_original_led_param(handle, selected)
            if original_7 is None:
                write_log("FAIL: Could not read original LEDPARAM (0x87).")
                return False
            write_log("PASS: Original LEDPARAM = " + self.encode_led_param_hex(original_7))

            ok_y, applied_mode = self._apply_yellow_stage(handle, original_7, selected, write_log)
            if not ok_y:
                return False
            write_log(f"PASS: Yellow in active mode {applied_mode} active. Holding 3s...")
            time.sleep(3.0)

            if not self._apply_red_breathing_stage(handle, selected, write_log):
                return False
            write_log("PASS: Red Breathing active (Mode 2). Holding 3s...")
            time.sleep(3.0)

            preview_passed = True
        finally:
            if original_7 is not None:
                restore_ok = self._restore_original_led_param(handle, original_7, selected, write_log)
            _kernel32.CloseHandle(handle)

        return preview_passed and restore_ok

    def run_hardware_test_stage(
        self, stage: str, device_path: Optional[str], log: Optional[Callable[[str], None]]
    ) -> bool:
        write_log = log or (lambda msg: None)
        if not device_path:
            write_log("FAIL: X68 Pro HE HID interface path not found.")
            return False

        handle = self._open_device(device_path)
        if not handle or handle == INVALID_HANDLE_VALUE:
            write_log("FAIL: Could not open X68 Pro HE HID interface.")
            return False

        selected = [False]
        try:
            self._verified_device_path = None
            if not self._verify_x68_pro_he(handle, device_path, selected):
                write_log("FAIL: Device did not identify as X68 Pro HE (2901).")
                return False
            write_log("PASS: Identify confirmed X68 Pro HE (2901).")

            backup_path = self.get_test_backup_path()
            low_stage = (stage or "").lower()
            if low_stage in ("yellow", "red"):
                existing_hex = None
                if os.path.isfile(backup_path):
                    with open(backup_path, "r", encoding="utf-8") as f:
                        existing_hex = f.read()
                ok_dec, backup_7 = self.try_decode_led_param_hex(existing_hex)
                if not ok_dec or backup_7 is None:
                    original_7 = self._read_original_led_param(handle, selected)
                    if original_7 is None:
                        write_log("FAIL: Could not read original LEDPARAM (0x87).")
                        return False
                    backup_7 = original_7
                    original_hex = self.encode_led_param_hex(original_7)
                    os.makedirs(os.path.dirname(backup_path), exist_ok=True)
                    with open(backup_path, "w", encoding="utf-8", newline="") as f:
                        f.write(original_hex)
                    write_log("PASS: Original LEDPARAM saved = " + original_hex)
                else:
                    write_log("PASS: Using existing backup LEDPARAM = " + self.encode_led_param_hex(backup_7))

                if low_stage == "yellow":
                    ok_y, applied_mode = self._apply_yellow_stage(handle, backup_7, selected, write_log)
                    if not ok_y:
                        return False
                    write_log(f"PASS: Stage 1 (Yellow in active mode {applied_mode}) active.")
                    return True

                if not self._apply_red_breathing_stage(handle, selected, write_log):
                    return False
                write_log("PASS: Stage 2 (Red Breathing, Mode 2) active.")
                return True

            if low_stage == "restore":
                if not os.path.isfile(backup_path):
                    write_log("FAIL: Backup file not found at " + backup_path)
                    return False
                with open(backup_path, "r", encoding="utf-8") as f:
                    hex_str = f.read()
                ok_dec, original_7 = self.try_decode_led_param_hex(hex_str)
                if not ok_dec or original_7 is None:
                    write_log("FAIL: Backup file contains invalid LEDPARAM hex.")
                    return False
                if not self._restore_original_led_param(handle, original_7, selected, write_log):
                    return False
                try:
                    os.remove(backup_path)
                except Exception:
                    pass
                write_log("PASS: Stage 3 (Original LEDPARAM restored) = " + self.encode_led_param_hex(original_7))
                return True

            write_log(f"FAIL: Unknown test stage '{stage}'.")
            return False
        finally:
            _kernel32.CloseHandle(handle)

    @classmethod
    def _read_original_led_param(cls, handle: int, selected: list[bool]) -> Optional[bytes]:
        initial_led = cls._relay_roundtrip(
            handle, cls.build_bit7_packet(cls.OP_GET_LED_PARAM), cls.OP_GET_LED_PARAM, selected
        )
        if initial_led is None or initial_led[2] == 0:
            return None
        return bytes(initial_led[2:9])

    @classmethod
    def _apply_yellow_stage(
        cls, handle: int, saved_7_bytes: bytes, selected: list[bool], write_log: Callable[[str], None]
    ) -> Tuple[bool, int]:
        pkt = cls.build_warning_yellow_packet(saved_7_bytes)
        applied_mode = pkt[2]
        if not cls._relay_send(handle, pkt, selected):
            write_log("FAIL: Yellow LEDPARAM send failed.")
            return False, applied_mode
        time.sleep(0.2)

        read = cls._relay_roundtrip(
            handle, cls.build_bit7_packet(cls.OP_GET_LED_PARAM), cls.OP_GET_LED_PARAM, selected
        )
        if read is None or read[2] != applied_mode or read[6] != 255 or read[7] != 200 or read[8] != 0:
            write_log("FAIL: Yellow LEDPARAM readback mismatch.")
            return False, applied_mode
        return True, applied_mode

    @classmethod
    def _apply_red_breathing_stage(
        cls, handle: int, selected: list[bool], write_log: Callable[[str], None]
    ) -> bool:
        if not cls._relay_send(handle, cls.build_red_breathing_packet(), selected):
            write_log("FAIL: Mode 2 (Red Breathing) send failed.")
            return False
        time.sleep(0.2)

        mode2_read = cls._relay_roundtrip(
            handle, cls.build_bit7_packet(cls.OP_GET_LED_PARAM), cls.OP_GET_LED_PARAM, selected
        )
        if mode2_read is None or mode2_read[2] != cls.MODE_BREATHING:
            write_log("FAIL: Mode 2 readback mismatch.")
            return False
        return True

    @classmethod
    def _restore_original_led_param(
        cls, handle: int, original_7: bytes, selected: list[bool], write_log: Callable[[str], None]
    ) -> bool:
        if not cls._relay_send(handle, cls.build_restore_led_param_packet(original_7), selected):
            write_log("FAIL: Could not send restore LEDPARAM packet.")
            return False

        time.sleep(0.2)
        restored_read = cls._relay_roundtrip(
            handle, cls.build_bit7_packet(cls.OP_GET_LED_PARAM), cls.OP_GET_LED_PARAM, selected
        )
        if restored_read is None:
            write_log("FAIL: Could not confirm original LEDPARAM restore.")
            return False

        restored_hex = cls.encode_led_param_hex(restored_read[2:9])
        restore_ok = restored_hex == cls.encode_led_param_hex(original_7)
        write_log(
            ("PASS: Restored original LEDPARAM = " + restored_hex)
            if restore_ok
            else ("FAIL: Restored LEDPARAM mismatch: got " + restored_hex)
        )
        return restore_ok

    def _verify_x68_pro_he(self, handle: int, device_path: str, selected: list[bool]) -> bool:
        if self._verified_device_path and self._verified_device_path.lower() == device_path.lower():
            return True

        reply = self._relay_roundtrip(
            handle, self.build_bit7_packet(self.OP_GET_USB_VERSION), self.OP_GET_USB_VERSION, selected
        )
        if reply is None:
            return False

        dev_id = reply[2] | (reply[3] << 8) | (reply[4] << 16) | (reply[5] << 24)
        if dev_id != self.EXPECTED_DEVICE_ID:
            return False

        self._verified_device_path = device_path
        return True

    @staticmethod
    def _open_device(device_path: str) -> int:
        return _kernel32.CreateFileW(
            device_path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            0,
            None,
        )

    @classmethod
    def _set_feature(cls, handle: int, data: bytes) -> bool:
        buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        return bool(_hid.HidD_SetFeature(handle, buf, len(data)))

    @classmethod
    def _get_feature(cls, handle: int, length: int = 65) -> Optional[bytes]:
        buf = (ctypes.c_ubyte * length)()
        if not _hid.HidD_GetFeature(handle, buf, length):
            return None
        return bytes(buf)

    @classmethod
    def _query_receiver_status(cls, handle: int) -> Optional[bytes]:
        if not cls._set_feature(handle, cls.build_bit7_packet(cls.OP_RECEIVER_STATUS)):
            return None
        time.sleep(0.015)
        return cls._get_feature(handle, 65)

    @classmethod
    def _relay_send(cls, handle: int, packet65: bytes, selected: list[bool]) -> bool:
        can_send = False
        deadline = time.monotonic() + 0.5
        while True:
            st = cls._query_receiver_status(handle)
            if st is not None:
                if st[4] != 0:
                    return False
                if st[6] == 1:
                    can_send = True
                    break
            if time.monotonic() >= deadline:
                break
            time.sleep(0.015)

        if not can_send:
            selected[0] = False
            return False

        if not selected[0]:
            sel = cls.build_bit7_packet(cls.OP_RECEIVER_SELECT, cls.TARGET_KEYBOARD)
            if not cls._set_feature(handle, sel):
                return False
            time.sleep(0.015)
            selected[0] = True

        if not cls._set_feature(handle, packet65):
            return False
        time.sleep(0.015)
        return True

    @classmethod
    def _relay_roundtrip(
        cls, handle: int, cmd65: bytes, expected_opcode: int, selected: list[bool]
    ) -> Optional[bytes]:
        if not cls._relay_send(handle, cmd65, selected):
            return None

        ready = False
        deadline = time.monotonic() + 1.0
        while True:
            st = cls._query_receiver_status(handle)
            if st is not None and st[1] == 1:
                ready = True
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(0.02)

        if not ready:
            return None

        rel = cls.build_bit7_packet(cls.OP_RECEIVER_RELEASE)
        if not cls._set_feature(handle, rel):
            return None

        time.sleep(0.015)
        resp = cls._get_feature(handle, 65)
        if resp is None or resp[1] != expected_opcode:
            return None
        return resp
