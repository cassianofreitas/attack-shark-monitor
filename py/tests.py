from __future__ import annotations

import ctypes
import io
import os
import re
import shutil
import sys
import tempfile
import uuid
import zipfile
from ctypes import wintypes

_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

from py import __version__
from py.config_store import AppConfig, ConfigStore
from py.gdiplus_renderer import GdiplusSession, render_tray_hicon, render_widget_hbitmap
from py.hid_battery_reader import DeviceBatteryStatus, DeviceKind, HidBatteryReader
from py.led_alert_controller import BatteryAlertTier, KeyboardLedAlertController
from py.taskbar_layout import Rect, TaskbarInfo, TaskbarLayoutEngine, XInterval
from py.updater import (
    apply_update_from_zip_bytes,
    is_newer_version,
    is_trusted_github_url,
    parse_semver,
)

_gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi32.DeleteObject.restype = wintypes.BOOL
_user32.DestroyIcon.argtypes = [wintypes.HICON]
_user32.DestroyIcon.restype = wintypes.BOOL

_failures = 0


def assert_true(condition: bool, message: str) -> None:
    global _failures
    if not condition:
        _failures += 1
        print(f"FAIL: {message}", file=sys.stderr)


def assert_equal(expected: object, actual: object, message: str) -> None:
    global _failures
    if expected != actual:
        _failures += 1
        print(f"FAIL: {message} (expected={expected!r}, actual={actual!r})", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    # 1. Real X68 Pro HE online packet (98%)
    kbd_online = bytearray(65)
    kbd_online[2] = 0x62
    kbd_online[3] = 0x64
    kbd_online[4] = 0x00
    kbd_online[5] = 0x01
    r1 = HidBatteryReader.parse_f7_report(kbd_online, DeviceKind.KEYBOARD)
    assert_true(r1.is_valid, "kbdOnline IsValid")
    assert_true(r1.is_online, "kbdOnline IsOnline")
    assert_equal(98, r1.battery_percent, "kbdOnline BatteryPercent")

    # 2. Real X3 Pro online packet (92%)
    mouse_online = bytearray(65)
    mouse_online[2] = 0x00
    mouse_online[3] = 0x5C
    mouse_online[4] = 0x01
    mouse_online[5] = 0x00
    r2 = HidBatteryReader.parse_f7_report(mouse_online, DeviceKind.MOUSE)
    assert_true(r2.is_valid, "mouseOnline IsValid")
    assert_true(r2.is_online, "mouseOnline IsOnline")
    assert_equal(92, r2.battery_percent, "mouseOnline BatteryPercent")

    # 3. Offline / sleeping keyboard
    kbd_offline = bytearray(65)
    kbd_offline[4] = 0x01
    r3 = HidBatteryReader.parse_f7_report(kbd_offline, DeviceKind.KEYBOARD)
    assert_true(r3.is_valid, "kbdOffline IsValid")
    assert_true(not r3.is_online, "kbdOffline !IsOnline")
    assert_equal(None, r3.battery_percent, "kbdOffline BatteryPercent is None")

    # 4. Offline / sleeping mouse
    mouse_offline = bytearray(65)
    mouse_offline[5] = 0x01
    r4 = HidBatteryReader.parse_f7_report(mouse_offline, DeviceKind.MOUSE)
    assert_true(r4.is_valid, "mouseOffline IsValid")
    assert_true(not r4.is_online, "mouseOffline !IsOnline")
    assert_equal(None, r4.battery_percent, "mouseOffline BatteryPercent is None")

    # 5. Garbage >100% value while online flag is 0
    garbage = bytearray(65)
    garbage[2] = 0xFF
    garbage[4] = 0x00
    r5 = HidBatteryReader.parse_f7_report(garbage, DeviceKind.KEYBOARD)
    assert_true(not r5.is_valid, "garbage >100% IsValid == False")

    # 6. Null, short, and all-zero buffers
    assert_true(not HidBatteryReader.parse_f7_report(None, DeviceKind.KEYBOARD).is_valid, "null buffer invalid")
    assert_true(not HidBatteryReader.parse_f7_report(bytearray(4), DeviceKind.MOUSE).is_valid, "short buffer invalid")
    all_zero = bytearray(65)
    assert_true(not HidBatteryReader.parse_f7_report(all_zero, DeviceKind.KEYBOARD).is_valid, "all-zero kbd invalid")
    assert_true(not HidBatteryReader.parse_f7_report(all_zero, DeviceKind.MOUSE).is_valid, "all-zero mouse invalid")
    kbd_zero_online = bytearray(65)
    kbd_zero_online[2] = 0x00
    kbd_zero_online[4] = 0x00
    kbd_zero_online[5] = 0x01
    r_zero = HidBatteryReader.parse_f7_report(kbd_zero_online, DeviceKind.KEYBOARD)
    assert_true(r_zero.is_valid and r_zero.is_online, "0% online with non-zero payload valid")
    assert_equal(0, r_zero.battery_percent, "0% online BatteryPercent")

    # 7. MergeIntervals merges overlapping and clamps bounds
    raw_intervals = [
        XInterval(-10, 50),
        XInterval(40, 100),
        XInterval(200, 260),
        XInterval(2400, 2700),
    ]
    merged = TaskbarLayoutEngine.merge_intervals(raw_intervals, 0, 2560)
    assert_equal(3, len(merged), "MergeIntervals count")
    assert_equal(0, merged[0].start, "merged[0].Start")
    assert_equal(100, merged[0].end, "merged[0].End")
    assert_equal(200, merged[1].start, "merged[1].Start")
    assert_equal(260, merged[1].end, "merged[1].End")
    assert_equal(2400, merged[2].start, "merged[2].Start")
    assert_equal(2560, merged[2].end, "merged[2].End")

    # 8. Clamp against left Start/Apps and right Tray/Clock with padding
    primary_obstacles = [XInterval(0, 120), XInterval(2360, 2560)]
    assert_equal(124, TaskbarLayoutEngine.resolve_safe_x(0, 2560, 134, 80, primary_obstacles, 4), "clamped right of Start+pad")
    assert_equal(2222, TaskbarLayoutEngine.resolve_safe_x(0, 2560, 134, 2300, primary_obstacles, 4), "clamped left of Tray+pad")

    # 9. Avoid third-party widget next to Tray
    with_claude = [XInterval(0, 120), XInterval(2120, 2356), XInterval(2360, 2560)]
    x_next_to_claude = TaskbarLayoutEngine.resolve_safe_x(0, 2560, 134, 2100, with_claude, 4)
    assert_equal(1982, x_next_to_claude, "lands cleanly left of third-party widget")

    # 10. Jump over center obstacle
    centered_icons = [XInterval(1000, 1560)]
    assert_equal(862, TaskbarLayoutEngine.resolve_safe_x(0, 2560, 134, 1180, centered_icons, 4), "jumps left of centered obstacle")
    assert_equal(1564, TaskbarLayoutEngine.resolve_safe_x(0, 2560, 134, 1300, centered_icons, 4), "jumps right of centered obstacle")

    # 11. Negative X coordinates on secondary left monitor
    sec_obstacles = [XInterval(-2560, -2480), XInterval(-180, 0)]
    assert_equal(-387, TaskbarLayoutEngine.resolve_safe_x(-2560, 0, 201, -240, sec_obstacles, 6), "secondary monitor negative X")

    # 12. Crowded taskbar fallback
    crowded = [XInterval(0, 2500)]
    assert_equal(2426, TaskbarLayoutEngine.resolve_safe_x(0, 2560, 134, 2450, crowded, 4), "crowded fallback")

    # 13. HasOverlap tolerance, edges, containment, null safety
    assert_true(not TaskbarLayoutEngine.has_overlap(x_next_to_claude, 134, with_claude, 2), "no overlap after ResolveSafeX")
    assert_true(not TaskbarLayoutEngine.has_overlap(1985, 134, with_claude, 2), "touching within 2px tolerance")
    assert_true(TaskbarLayoutEngine.has_overlap(1990, 134, with_claude, 2), "true overlap >2px")
    assert_true(TaskbarLayoutEngine.has_overlap(2350, 134, with_claude, 2), "right-edge overlap")
    assert_true(TaskbarLayoutEngine.has_overlap(2150, 100, with_claude, 2), "widget contained inside obstacle")
    assert_true(TaskbarLayoutEngine.has_overlap(450, 134, [XInterval(500, 520)], 2), "obstacle contained inside widget")
    assert_true(not TaskbarLayoutEngine.has_overlap(100, 134, None, 2), "null obstacles returns False")

    # 14. ResolveSafeX tight gap and narrow track
    tight_obstacles = [XInterval(0, 30), XInterval(170, 200)]
    assert_equal(30, TaskbarLayoutEngine.resolve_safe_x(0, 200, 134, 10, tight_obstacles, 4), "tight gap pad=0 fallback")
    assert_equal(100, TaskbarLayoutEngine.resolve_safe_x(100, 200, 134, 150, tight_obstacles, 4), "narrow track returns trackLeft")

    # 15. FindTaskbarByDeviceName & FindTaskbarForPoint
    tb_primary = TaskbarInfo(
        device_name=r"\\.\DISPLAY1",
        is_primary=True,
        monitor_bounds=Rect(0, 0, 2560, 1440),
        taskbar_rect=Rect(0, 1392, 2560, 48),
    )
    tb_secondary = TaskbarInfo(
        device_name=r"\\.\DISPLAY2",
        is_primary=False,
        monitor_bounds=Rect(-1920, 0, 1920, 1080),
        taskbar_rect=Rect(-1920, 1032, 1920, 48),
    )
    multi_bars = [tb_secondary, tb_primary]
    assert_true(TaskbarLayoutEngine.find_taskbar_by_device_name(None, r"\\.\DISPLAY1") is None, "FindTaskbarByDeviceName null")
    assert_equal(r"\\.\DISPLAY2", TaskbarLayoutEngine.find_taskbar_by_device_name(multi_bars, r"\\.\display2").device_name, "case-insensitive")
    assert_equal(r"\\.\DISPLAY1", TaskbarLayoutEngine.find_taskbar_by_device_name(multi_bars, r"\\.\UNKNOWN").device_name, "unknown -> primary")
    assert_equal(r"\\.\DISPLAY2", TaskbarLayoutEngine.find_taskbar_by_device_name([tb_secondary], None).device_name, "no primary -> first")

    assert_true(TaskbarLayoutEngine.find_taskbar_for_point(None, 10, 10) is None, "FindTaskbarForPoint null")
    assert_equal(r"\\.\DISPLAY2", TaskbarLayoutEngine.find_taskbar_for_point(multi_bars, -500, 1050).device_name, "inside secondary taskbar")
    assert_equal(r"\\.\DISPLAY1", TaskbarLayoutEngine.find_taskbar_for_point(multi_bars, 500, 500).device_name, "inside primary monitor")
    assert_equal(r"\\.\DISPLAY2", TaskbarLayoutEngine.find_taskbar_for_point(multi_bars, -2100, 500).device_name, "outside monitors picks nearest")

    # 16. ConfigStore atomic save_to_path / load_from_path roundtrip & clamping
    temp_dir = os.path.join(tempfile.gettempdir(), "AttackSharkPyTests_" + uuid.uuid4().hex)
    try:
        cfg_path = os.path.join(temp_dir, "config.ini")
        to_save = AppConfig()
        to_save.offset_from_right = 412
        to_save.locked = True
        to_save.poll_seconds = 25
        to_save.monitor_device_name = r"\\.\DISPLAY2"
        to_save.avoid_overlap = False
        to_save.battery_led_alert = False
        to_save.saved_led_param = "130304043584E4"

        ConfigStore.save_to_path(to_save, cfg_path)
        assert_true(os.path.isfile(cfg_path), "ConfigStore created config file")
        assert_true(not os.path.exists(cfg_path + ".tmp"), "ConfigStore cleaned up temp file")
        with open(cfg_path, "rb") as f:
            raw_bytes = f.read()
        assert_true(not raw_bytes.startswith(b"\xef\xbb\xbf"), "ConfigStore writes UTF-8 without BOM")

        loaded = ConfigStore.load_from_path(cfg_path)
        assert_equal(412, loaded.offset_from_right, "ConfigStore roundtrip OffsetFromRight")
        assert_true(loaded.locked, "ConfigStore roundtrip Locked")
        assert_equal(25, loaded.poll_seconds, "ConfigStore roundtrip PollSeconds")
        assert_equal(r"\\.\DISPLAY2", loaded.monitor_device_name, "ConfigStore roundtrip MonitorDeviceName")
        assert_true(not loaded.avoid_overlap, "ConfigStore roundtrip AvoidOverlap")
        assert_true(not loaded.battery_led_alert, "ConfigStore roundtrip BatteryLedAlert")
        assert_equal("130304043584E4", loaded.saved_led_param, "ConfigStore roundtrip SavedLedParam")

        to_save.offset_from_right = 180
        ConfigStore.save_to_path(to_save, cfg_path)
        assert_equal(180, ConfigStore.load_from_path(cfg_path).offset_from_right, "ConfigStore atomic overwrite")

        with open(cfg_path, "w", encoding="utf-8", newline="") as f:
            f.write("OffsetFromRight=-75\r\nPollSeconds=1\r\nMalformedLine\r\n")
        clamped_low = ConfigStore.load_from_path(cfg_path)
        assert_equal(0, clamped_low.offset_from_right, "ConfigStore clamps negative OffsetFromRight")
        assert_equal(3, clamped_low.poll_seconds, "ConfigStore clamps low PollSeconds")

        with open(cfg_path, "w", encoding="utf-8", newline="") as f:
            f.write("PollSeconds=999\r\n")
        clamped_high = ConfigStore.load_from_path(cfg_path)
        assert_equal(300, clamped_high.poll_seconds, "ConfigStore clamps high PollSeconds")
        assert_true(clamped_high.battery_led_alert, "ConfigStore defaults BatteryLedAlert to True")
        assert_equal("", clamped_high.saved_led_param, "ConfigStore defaults SavedLedParam to empty")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    # 17. KeyboardLedAlertController Bit7 and Bit8 packet builders & checksums
    p_f7 = KeyboardLedAlertController.build_bit7_packet(0xF7)
    assert_equal(65, len(p_f7), "BuildBit7Packet length")
    assert_equal(0x00, p_f7[0], "BuildBit7Packet report ID 0")
    assert_equal(0x08, p_f7[8], "BuildBit7Packet 0xF7 checksum")

    p_8f = KeyboardLedAlertController.build_bit7_packet(0x8F)
    assert_equal(0x70, p_8f[8], "BuildBit7Packet 0x8F checksum")

    p_f6 = KeyboardLedAlertController.build_bit7_packet(0xF6, 0x0A)
    assert_equal(0xFF, p_f6[8], "BuildBit7Packet [0xF6, 0x0A] checksum")

    p_red = KeyboardLedAlertController.build_red_breathing_packet()
    assert_equal(0x07, p_red[1], "RedBreathing opcode")
    assert_equal(2, p_red[2], "RedBreathing mode")
    assert_equal(1, p_red[3], "RedBreathing wire speed")
    assert_equal(4, p_red[4], "RedBreathing brightness")
    assert_equal(7, p_red[5], "RedBreathing fixed flag")
    assert_equal(255, p_red[6], "RedBreathing R")
    assert_equal(0, p_red[7], "RedBreathing G")
    assert_equal(0, p_red[8], "RedBreathing B")
    assert_equal(0xEB, p_red[9], "RedBreathing Bit8 checksum")

    # 18. BuildWarningYellowPacket
    p_y19 = KeyboardLedAlertController.build_warning_yellow_packet(bytes([0x13, 0x03, 0x04, 0x04, 0x35, 0x84, 0xE4]))
    assert_equal(0x07, p_y19[1], "WarningYellow19 opcode")
    assert_equal(0x13, p_y19[2], "WarningYellow19 preserves mode 19")
    assert_equal(0x03, p_y19[3], "WarningYellow19 preserves wire speed 3")
    assert_equal(0x04, p_y19[4], "WarningYellow19 preserves brightness 4")
    assert_equal(0x07, p_y19[5], "WarningYellow19 sets fixed flag 7")
    assert_equal(255, p_y19[6], "WarningYellow19 R = 255")
    assert_equal(200, p_y19[7], "WarningYellow19 G = 200")
    assert_equal(0, p_y19[8], "WarningYellow19 B = 0")
    assert_equal(0x10, p_y19[9], "WarningYellow19 Bit8 checksum")

    p_yopt = KeyboardLedAlertController.build_warning_yellow_packet(bytes([0x04, 0x01, 0x00, 0x24, 0x00, 0x00, 0x00]))
    assert_equal(0x04, p_yopt[2], "WarningYellowOpt preserves wave mode 4")
    assert_equal(0x02, p_yopt[4], "WarningYellowOpt bumps brightness < 2 to 2")
    assert_equal(0x27, p_yopt[5], "WarningYellowOpt preserves option nibble 2 with flag 7")

    p_yspec = KeyboardLedAlertController.build_warning_yellow_packet(bytes([0x03, 0x01, 0x03, 0x18, 0x00, 0x00, 0x00]))
    assert_equal(KeyboardLedAlertController.MODE_STATIC, p_yspec[2], "WarningYellow Spectrum fallback")
    assert_equal(0x07, p_yspec[5], "WarningYellow resets option nibble on fallback")

    p_y13 = KeyboardLedAlertController.build_warning_yellow_packet(bytes([13, 0x02, 0x04, 0x10, 0, 200, 200]))
    assert_equal(KeyboardLedAlertController.MODE_STATIC, p_y13[2], "WarningYellow mode 13 fallback")
    assert_equal(0x07, p_y13[5], "WarningYellow mode 13 resets option nibble")

    p_y22 = KeyboardLedAlertController.build_warning_yellow_packet(bytes([22, 0x02, 0x04, 0x10, 0, 0, 0]))
    assert_equal(KeyboardLedAlertController.MODE_STATIC, p_y22[2], "WarningYellow mode >= 20 fallback")

    p_ynull = KeyboardLedAlertController.build_warning_yellow_packet(None)
    assert_equal(KeyboardLedAlertController.MODE_STATIC, p_ynull[2], "WarningYellow None fallback")
    assert_equal(0x07, p_ynull[5], "WarningYellow None flag 7")
    assert_equal(255, p_ynull[6], "WarningYellow None R")
    assert_equal(200, p_ynull[7], "WarningYellow None G")
    assert_equal(0, p_ynull[8], "WarningYellow None B")

    # 19. SavedLedParam hex roundtrip & restore packet
    orig7 = bytes([0x13, 0x03, 0x04, 0x04, 0x35, 0x84, 0xE4])
    encoded7 = KeyboardLedAlertController.encode_led_param_hex(orig7)
    assert_equal("130304043584E4", encoded7, "EncodeLedParamHex")

    ok_dec, decoded7 = KeyboardLedAlertController.try_decode_led_param_hex(encoded7)
    assert_true(ok_dec and decoded7 is not None, "TryDecodeLedParamHex valid")
    assert_equal(7, len(decoded7), "TryDecodeLedParamHex length")
    assert_equal(0x13, decoded7[0], "TryDecodeLedParamHex byte 0")
    assert_equal(0xE4, decoded7[6], "TryDecodeLedParamHex byte 6")

    restore_pkt = KeyboardLedAlertController.build_restore_led_param_packet(decoded7)
    assert_equal(0x07, restore_pkt[1], "RestoreLedParam opcode")
    assert_equal(0x13, restore_pkt[2], "RestoreLedParam mode")
    assert_equal(0xE4, restore_pkt[8], "RestoreLedParam B")
    sum8 = sum(restore_pkt[1:9])
    assert_equal(0xFF - (sum8 & 0xFF), restore_pkt[9], "RestoreLedParam Bit8 checksum")

    assert_true(not KeyboardLedAlertController.try_decode_led_param_hex(None)[0], "TryDecodeLedParamHex None")
    assert_true(not KeyboardLedAlertController.try_decode_led_param_hex("1234")[0], "TryDecodeLedParamHex short")
    assert_true(not KeyboardLedAlertController.try_decode_led_param_hex("000304043584E4")[0], "TryDecodeLedParamHex mode 0")
    assert_true(not KeyboardLedAlertController.try_decode_led_param_hex("ZZZZZZZZZZZZZZ")[0], "TryDecodeLedParamHex non-hex")

    # 20. ComputeTargetTier state machine & hysteresis
    assert_equal(BatteryAlertTier.NONE, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.NONE, 30, True), "None at 30%")
    assert_equal(BatteryAlertTier.WARNING_YELLOW, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.NONE, 29, True), "None at 29%")
    assert_equal(BatteryAlertTier.CRITICAL_RED_BREATHING, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.NONE, 19, True), "None at 19%")

    assert_equal(BatteryAlertTier.WARNING_YELLOW, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.WARNING_YELLOW, 30, True), "Warning at 30%")
    assert_equal(BatteryAlertTier.WARNING_YELLOW, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.WARNING_YELLOW, 31, True), "Warning at 31%")
    assert_equal(BatteryAlertTier.NONE, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.WARNING_YELLOW, 32, True), "Warning at 32%")
    assert_equal(BatteryAlertTier.CRITICAL_RED_BREATHING, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.WARNING_YELLOW, 19, True), "Warning at 19%")

    assert_equal(BatteryAlertTier.CRITICAL_RED_BREATHING, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.CRITICAL_RED_BREATHING, 20, True), "Critical at 20%")
    assert_equal(BatteryAlertTier.CRITICAL_RED_BREATHING, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.CRITICAL_RED_BREATHING, 21, True), "Critical at 21%")
    assert_equal(BatteryAlertTier.WARNING_YELLOW, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.CRITICAL_RED_BREATHING, 22, True), "Critical at 22%")
    assert_equal(BatteryAlertTier.NONE, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.CRITICAL_RED_BREATHING, 32, True), "Critical at 32%")

    assert_equal(BatteryAlertTier.NONE, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.WARNING_YELLOW, 10, False), "Alert disabled")
    assert_equal(BatteryAlertTier.NONE, KeyboardLedAlertController.compute_target_tier(BatteryAlertTier.CRITICAL_RED_BREATHING, 5, False), "Alert disabled from Critical")

    # 21. ResolveColorFromLedParam
    assert_equal((0, 255, 255), KeyboardLedAlertController.resolve_color_from_led_param(bytes([0x13, 0x03, 0x04, 0x04, 0x35, 0x84, 0xE4])), "ResolveColor nibble 4")
    assert_equal((120, 40, 255), KeyboardLedAlertController.resolve_color_from_led_param(bytes([0x01, 0x02, 0x04, 0x07, 120, 40, 255])), "ResolveColor fixed custom")
    assert_equal((255, 255, 255), KeyboardLedAlertController.resolve_color_from_led_param(bytes([0x01, 0x02, 0x04, 0x07, 0xFA, 0xFA, 0xFA])), "ResolveColor fixed 0xFA white")
    assert_equal((0, 229, 255), KeyboardLedAlertController.resolve_color_from_led_param(bytes([0x04, 0x02, 0x04, 0x08, 0, 0, 0])), "ResolveColor rainbow dark fallback")

    # 22. ComputeSegmentFillRatio
    assert_true(abs(KeyboardLedAlertController.compute_segment_fill_ratio(0, 0) - 0.0) < 0.001, "0% seg 0 is 0")
    for seg in range(7):
        assert_true(abs(KeyboardLedAlertController.compute_segment_fill_ratio(73, seg) - 1.0) < 0.001, f"73% seg {seg} is 1")
    assert_true(abs(KeyboardLedAlertController.compute_segment_fill_ratio(73, 7) - 0.3) < 0.001, "73% seg 7 is 0.3")
    assert_true(abs(KeyboardLedAlertController.compute_segment_fill_ratio(73, 8) - 0.0) < 0.001, "73% seg 8 is 0")
    assert_true(abs(KeyboardLedAlertController.compute_segment_fill_ratio(73, 9) - 0.0) < 0.001, "73% seg 9 is 0")
    assert_true(abs(KeyboardLedAlertController.compute_segment_fill_ratio(100, 9) - 1.0) < 0.001, "100% seg 9 is 1")
    assert_true(abs(KeyboardLedAlertController.compute_segment_fill_ratio(50, -1) - 0.0) < 0.001, "seg -1 is 0")
    assert_true(abs(KeyboardLedAlertController.compute_segment_fill_ratio(50, 10) - 0.0) < 0.001, "seg 10 is 0")

    # 23. RectCoversRect & ComputeMonitorWorkArea
    mon_primary = Rect(0, 0, 2560, 1080)
    tb_bottom = Rect(0, 1032, 2560, 48)
    mon_sec = Rect(-2560, 0, 1707, 1067)
    tb_top = Rect(-2560, 0, 1707, 48)

    assert_true(TaskbarLayoutEngine.rect_covers_rect(mon_primary, mon_primary, 2), "RectCoversRect exact")
    assert_true(TaskbarLayoutEngine.rect_covers_rect(Rect(2, 2, 2556, 1076), mon_primary, 2), "RectCoversRect 2px tolerance")
    assert_true(not TaskbarLayoutEngine.rect_covers_rect(Rect(0, 0, 2560, 1032), mon_primary, 2), "RectCoversRect workarea false")
    assert_true(TaskbarLayoutEngine.rect_covers_rect(mon_sec, mon_sec, 2), "RectCoversRect negative-X")
    assert_true(not TaskbarLayoutEngine.rect_covers_rect(Rect(0, 0, 0, 1080), mon_primary, 2), "RectCoversRect zero-width")
    assert_true(not TaskbarLayoutEngine.rect_covers_rect(mon_primary, Rect(0, 0, 100, 0), 2), "RectCoversRect zero-height")

    work_bottom = TaskbarLayoutEngine.compute_monitor_work_area(mon_primary, tb_bottom)
    assert_equal((0, 0, 2560, 1032), (work_bottom.left, work_bottom.top, work_bottom.width, work_bottom.height), "ComputeMonitorWorkArea bottom")

    work_top = TaskbarLayoutEngine.compute_monitor_work_area(mon_sec, tb_top)
    assert_equal((-2560, 48, 1707, 1019), (work_top.left, work_top.top, work_top.width, work_top.height), "ComputeMonitorWorkArea top")

    work_empty = TaskbarLayoutEngine.compute_monitor_work_area(mon_primary, Rect())
    assert_equal(1080, work_empty.height, "ComputeMonitorWorkArea empty taskbar")

    # 24. GDI+ widget bitmap & tray icon smoke test
    gdip = GdiplusSession()
    try:
        st_kbd = DeviceBatteryStatus(DeviceKind.KEYBOARD, "X68 Pro HE", 0x3151, 0x5026)
        st_kbd.dongle_connected = True
        st_kbd.is_online = True
        st_kbd.battery_percent = 73

        st_mouse = DeviceBatteryStatus(DeviceKind.MOUSE, "X3 Pro", 0x3151, 0x503D)
        st_mouse.dongle_connected = True
        st_mouse.is_online = False
        st_mouse.last_known_percent = 88

        hbmp = render_widget_hbitmap(154, 46, 1.0, st_kbd, st_mouse, True, True, False, (0, 229, 255))
        assert_true(hbmp != 0, "render_widget_hbitmap returned non-zero HBITMAP")
        if hbmp:
            assert_true(bool(_gdi32.DeleteObject(hbmp)), "DeleteObject widget HBITMAP succeeded")

        hicon = render_tray_hicon(st_kbd, st_mouse, (0, 229, 255))
        assert_true(hicon != 0, "render_tray_hicon returned non-zero HICON")
        if hicon:
            assert_true(bool(_user32.DestroyIcon(hicon)), "DestroyIcon tray HICON succeeded")
    finally:
        gdip.close()

    # 25. SemVer format on py.__version__
    assert_true(
        bool(re.match(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$", __version__)),
        "py.__version__ follows SemVer",
    )

    # 26. Updater SemVer parsing, trusted URL validation, and safe zip extraction
    assert_equal((1, 2, 3), parse_semver("v1.2.3"), "parse_semver with v prefix")
    assert_equal((1, 0, 0), parse_semver("1.0.0-beta.1"), "parse_semver with prerelease")
    assert_true(parse_semver("invalid") is None, "parse_semver rejects invalid")
    assert_true(is_newer_version("v1.0.1", "1.0.0"), "is_newer_version patch bump")
    assert_true(is_newer_version("1.1.0", "1.0.9"), "is_newer_version minor bump")
    assert_true(not is_newer_version("1.0.0", "1.0.0"), "is_newer_version equal false")
    assert_true(not is_newer_version("1.0.0-rc.1", "1.0.0"), "is_newer_version prerelease of same version false")
    assert_true(is_newer_version("1.0.0", "1.0.0-rc.1"), "is_newer_version final newer than prerelease")

    assert_true(is_trusted_github_url("https://api.github.com/repos/a/b/zipball/v1.0.1"), "trusted api.github.com")
    assert_true(is_trusted_github_url("https://codeload.github.com/a/b/legacy.zip/refs/tags/v1.0.1"), "trusted codeload")
    assert_true(not is_trusted_github_url("http://github.com/a/b"), "rejects http")
    assert_true(not is_trusted_github_url("https://evil.example.com/update.zip"), "rejects untrusted host")

    upd_dir = os.path.join(tempfile.gettempdir(), "AttackSharkUpdTests_" + uuid.uuid4().hex)
    try:
        os.makedirs(os.path.join(upd_dir, "py"), exist_ok=True)
        with open(os.path.join(upd_dir, "attack_shark_monitor.pyw"), "w", encoding="utf-8") as f:
            f.write("x = 1\n")

        buf_ok = io.BytesIO()
        with zipfile.ZipFile(buf_ok, "w", zipfile.ZIP_DEFLATED) as zf:
            prefix = "cassianofreitas-attack-shark-monitor-abc123/"
            zf.writestr(prefix + "attack_shark_monitor.pyw", "x = 2\n")
            zf.writestr(prefix + "py/__init__.py", '__version__ = "1.0.1"\n')
            zf.writestr(prefix + "py/updater.py", "def ok():\n    return True\n")
            zf.writestr(prefix + "../../evil.txt", "blocked")
            zf.writestr(prefix + "extra.exe", "blocked")

        ok_upd, msg_upd = apply_update_from_zip_bytes(buf_ok.getvalue(), upd_dir)
        assert_true(ok_upd, f"apply_update_from_zip_bytes valid succeeded: {msg_upd}")
        with open(os.path.join(upd_dir, "attack_shark_monitor.pyw"), "r", encoding="utf-8") as f:
            assert_equal("x = 2\n", f.read(), "apply_update_from_zip_bytes updated entry script")
        with open(os.path.join(upd_dir, "py", "__init__.py"), "r", encoding="utf-8") as f:
            assert_equal('__version__ = "1.0.1"\n', f.read(), "apply_update_from_zip_bytes updated py/__init__.py")
        assert_true(not os.path.exists(os.path.join(upd_dir, "extra.exe")), "disallowed exe skipped")
        assert_true(not os.path.exists(os.path.abspath(os.path.join(upd_dir, "..", "..", "evil.txt"))), "zip slip skipped")

        # Syntax error in zip must abort before overwriting existing files
        buf_bad = io.BytesIO()
        with zipfile.ZipFile(buf_bad, "w", zipfile.ZIP_DEFLATED) as zf:
            prefix = "cassianofreitas-attack-shark-monitor-bad/"
            zf.writestr(prefix + "attack_shark_monitor.pyw", "x = 3\n")
            zf.writestr(prefix + "py/__init__.py", "def broken(:\n")

        ok_bad, _ = apply_update_from_zip_bytes(buf_bad.getvalue(), upd_dir)
        assert_true(not ok_bad, "apply_update_from_zip_bytes rejects syntax error")
        with open(os.path.join(upd_dir, "attack_shark_monitor.pyw"), "r", encoding="utf-8") as f:
            assert_equal("x = 2\n", f.read(), "syntax error aborts before modifying files")
    finally:
        shutil.rmtree(upd_dir, ignore_errors=True)

    if _failures > 0:
        return 1

    print("ALL TESTS PASSED")

    if args and args[0].lower() == "--live":
        reader = HidBatteryReader()
        devices = reader.read_devices()
        for d in devices:
            bat = f"{d.battery_percent}%" if d.battery_percent is not None else "--"
            raw_hex = d.raw_hex if d.raw_hex else "-"
            print(
                f"LIVE: {d.name} ({d.vendor_id:04X}:{d.product_id:04X}) | "
                f"Dongle={d.dongle_connected} | Online={d.is_online} | "
                f"Battery={bat} | Hex={raw_hex}"
            )
        bars = TaskbarLayoutEngine.get_all_taskbars()
        print(f"LIVE: Taskbars={len(bars)}")
        for b in bars:
            uia_ok, obs = TaskbarLayoutEngine.try_get_obstacles(b, 0)
            print(
                f"LIVE: {b.device_name} | Primary={b.is_primary} | "
                f"DPI={b.dpi_scale:.2f} | UIA_OK={uia_ok} | Obstacles={len(obs)}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
