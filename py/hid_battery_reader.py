from __future__ import annotations

import ctypes
import struct
import time
from ctypes import wintypes
from enum import IntEnum
from typing import List, Optional, Set, Tuple


class DeviceKind(IntEnum):
    KEYBOARD = 0
    MOUSE = 1


class DeviceBatteryStatus:
    def __init__(
        self,
        kind: DeviceKind,
        name: str,
        vendor_id: int,
        product_id: int,
    ) -> None:
        self.kind: DeviceKind = kind
        self.name: str = name
        self.vendor_id: int = vendor_id
        self.product_id: int = product_id
        self.battery_percent: Optional[int] = None
        self.is_online: bool = False
        self.dongle_connected: bool = False
        self.last_known_percent: Optional[int] = None
        self.raw_hex: str = ""


class ParsedF7Result:
    def __init__(
        self,
        battery_percent: Optional[int] = None,
        is_online: bool = False,
        is_valid: bool = False,
    ) -> None:
        self.battery_percent: Optional[int] = battery_percent
        self.is_online: bool = is_online
        self.is_valid: bool = is_valid


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class _SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", _GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class _HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", ctypes.c_ulong),
        ("VendorID", ctypes.c_ushort),
        ("ProductID", ctypes.c_ushort),
        ("VersionNumber", ctypes.c_ushort),
    ]


class _HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", ctypes.c_ushort),
        ("UsagePage", ctypes.c_ushort),
        ("InputReportByteLength", ctypes.c_ushort),
        ("OutputReportByteLength", ctypes.c_ushort),
        ("FeatureReportByteLength", ctypes.c_ushort),
        ("Reserved", ctypes.c_ushort * 17),
        ("NumberLinkCollectionNodes", ctypes.c_ushort),
        ("NumberInputButtonCaps", ctypes.c_ushort),
        ("NumberInputValueCaps", ctypes.c_ushort),
        ("NumberInputDataIndices", ctypes.c_ushort),
        ("NumberOutputButtonCaps", ctypes.c_ushort),
        ("NumberOutputValueCaps", ctypes.c_ushort),
        ("NumberOutputDataIndices", ctypes.c_ushort),
        ("NumberFeatureButtonCaps", ctypes.c_ushort),
        ("NumberFeatureValueCaps", ctypes.c_ushort),
        ("NumberFeatureDataIndices", ctypes.c_ushort),
    ]


_hid = ctypes.WinDLL("hid", use_last_error=True)
_setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(_GUID)]
_hid.HidD_GetHidGuid.restype = None

_hid.HidD_GetAttributes.argtypes = [wintypes.HANDLE, ctypes.POINTER(_HIDD_ATTRIBUTES)]
_hid.HidD_GetAttributes.restype = wintypes.BOOLEAN

_hid.HidD_GetPreparsedData.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
_hid.HidD_GetPreparsedData.restype = wintypes.BOOLEAN

_hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
_hid.HidD_FreePreparsedData.restype = wintypes.BOOLEAN

_hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(_HIDP_CAPS)]
_hid.HidP_GetCaps.restype = ctypes.c_long

_hid.HidD_SetFeature.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_ulong]
_hid.HidD_SetFeature.restype = wintypes.BOOLEAN

_hid.HidD_GetFeature.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_ulong]
_hid.HidD_GetFeature.restype = wintypes.BOOLEAN

_setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(_GUID),
    wintypes.LPCWSTR,
    wintypes.HWND,
    wintypes.DWORD,
]
_setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p

_setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.POINTER(_GUID),
    wintypes.DWORD,
    ctypes.POINTER(_SP_DEVICE_INTERFACE_DATA),
]
_setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL

_setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(_SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.c_void_p,
]
_setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL

_setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
_setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL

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

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
HIDP_STATUS_SUCCESS = 0x00110000


class _CachedVendorInterface:
    def __init__(self, device_path: str, product_id: int) -> None:
        self.device_path = device_path
        self.product_id = product_id


class _RawInterfaceReading:
    def __init__(self, product_id: int, report: bytes) -> None:
        self.product_id = product_id
        self.report = report


class HidBatteryReader:
    VENDOR_ID_ATTACK_SHARK = 0x3151
    PRODUCT_ID_X68_PRO_HE = 0x5026
    PRODUCT_ID_X3_PRO = 0x503D

    VENDOR_USAGE_PAGE = 0xFFFF
    VENDOR_USAGE = 0x0002
    EXPECTED_FEATURE_LENGTH = 65

    def __init__(self) -> None:
        self._last_keyboard_pct: Optional[int] = None
        self._last_mouse_pct: Optional[int] = None
        self._keyboard_miss_count: int = 0
        self._mouse_miss_count: int = 0
        self._cached_interfaces: Optional[List[_CachedVendorInterface]] = None

    @staticmethod
    def parse_f7_report(report: Optional[bytes | bytearray | list[int]], kind: DeviceKind) -> ParsedF7Result:
        result = ParsedF7Result()
        if report is None or len(report) < 7 or not HidBatteryReader._has_non_zero_payload(report):
            result.is_valid = False
            return result

        if kind == DeviceKind.KEYBOARD:
            online = report[4] == 0
            raw_pct = report[2]
        else:
            online = report[5] == 0
            raw_pct = report[3]

        if not online:
            result.battery_percent = None
            result.is_online = False
            result.is_valid = True
            return result

        if raw_pct > 100:
            result.is_valid = False
            return result

        result.battery_percent = int(raw_pct)
        result.is_online = True
        result.is_valid = True
        return result

    @staticmethod
    def _has_non_zero_payload(report: bytes | bytearray | list[int]) -> bool:
        for i in range(1, len(report)):
            if report[i] != 0:
                return True
        return False

    def get_keyboard_interface_path(self) -> Optional[str]:
        if not self._cached_interfaces:
            return None
        for cached in self._cached_interfaces:
            if cached is not None and cached.product_id == self.PRODUCT_ID_X68_PRO_HE and cached.device_path:
                return cached.device_path
        return None

    def read_devices(self) -> List[DeviceBatteryStatus]:
        kbd = DeviceBatteryStatus(
            DeviceKind.KEYBOARD, "X68 Pro HE", self.VENDOR_ID_ATTACK_SHARK, self.PRODUCT_ID_X68_PRO_HE
        )
        mouse = DeviceBatteryStatus(
            DeviceKind.MOUSE, "X3 Pro", self.VENDOR_ID_ATTACK_SHARK, self.PRODUCT_ID_X3_PRO
        )

        readings = self._query_all_vendor_interfaces()
        extras: List[_RawInterfaceReading] = []

        for r in readings:
            if r.product_id == self.PRODUCT_ID_X68_PRO_HE:
                self._last_keyboard_pct = self._apply_reading(kbd, r, self._last_keyboard_pct)
            elif r.product_id == self.PRODUCT_ID_X3_PRO:
                self._last_mouse_pct = self._apply_reading(mouse, r, self._last_mouse_pct)
            else:
                extras.append(r)

        for r in extras:
            as_kbd = self.parse_f7_report(r.report, DeviceKind.KEYBOARD)
            if not kbd.dongle_connected and as_kbd.is_valid and as_kbd.is_online:
                kbd.product_id = r.product_id
                self._last_keyboard_pct = self._apply_reading(kbd, r, self._last_keyboard_pct)
                continue

            as_mouse = self.parse_f7_report(r.report, DeviceKind.MOUSE)
            if not mouse.dongle_connected and as_mouse.is_valid and as_mouse.is_online:
                mouse.product_id = r.product_id
                self._last_mouse_pct = self._apply_reading(mouse, r, self._last_mouse_pct)

        self._keyboard_miss_count, self._last_keyboard_pct = self._update_disconnect_state(
            kbd, self._keyboard_miss_count, self._last_keyboard_pct
        )
        self._mouse_miss_count, self._last_mouse_pct = self._update_disconnect_state(
            mouse, self._mouse_miss_count, self._last_mouse_pct
        )

        return [kbd, mouse]

    @staticmethod
    def _update_disconnect_state(
        status: DeviceBatteryStatus, miss_count: int, last_known: Optional[int]
    ) -> Tuple[int, Optional[int]]:
        if status.dongle_connected:
            return 0, last_known

        status.last_known_percent = None
        miss_count += 1
        if miss_count >= 2:
            last_known = None
        return miss_count, last_known

    @classmethod
    def _apply_reading(
        cls,
        target: DeviceBatteryStatus,
        reading: _RawInterfaceReading,
        last_known: Optional[int],
    ) -> Optional[int]:
        parsed = cls.parse_f7_report(reading.report, target.kind)
        if target.dongle_connected and target.is_online and (not parsed.is_valid or not parsed.is_online):
            return last_known

        target.dongle_connected = True
        head = reading.report[: min(16, len(reading.report))]
        target.raw_hex = "-".join(f"{b:02X}" for b in head)

        if not parsed.is_valid:
            target.last_known_percent = last_known
            return last_known

        target.is_online = parsed.is_online
        if parsed.is_online and parsed.battery_percent is not None:
            target.battery_percent = parsed.battery_percent
            last_known = parsed.battery_percent
            target.last_known_percent = last_known
        else:
            target.battery_percent = None
            target.last_known_percent = last_known

        return last_known

    def _query_all_vendor_interfaces(self) -> List[_RawInterfaceReading]:
        readings: List[_RawInterfaceReading] = []
        probed_paths: Set[str] = set()
        valid_cached: List[_CachedVendorInterface] = []
        any_cached_failed = False
        has_primary_kbd = False
        has_primary_mouse = False

        if self._cached_interfaces:
            for cached in self._cached_interfaces:
                reading = self._try_probe_cached_interface(cached)
                if reading is not None:
                    readings.append(reading)
                    valid_cached.append(cached)
                    probed_paths.add(cached.device_path.lower())
                    if cached.product_id == self.PRODUCT_ID_X68_PRO_HE:
                        has_primary_kbd = True
                    elif cached.product_id == self.PRODUCT_ID_X3_PRO:
                        has_primary_mouse = True
                else:
                    any_cached_failed = True

            if not any_cached_failed and has_primary_kbd and has_primary_mouse:
                return readings

        hid_guid = _GUID()
        _hid.HidD_GetHidGuid(ctypes.byref(hid_guid))

        dev_info = _setupapi.SetupDiGetClassDevsW(
            ctypes.byref(hid_guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
        )
        if not dev_info or dev_info == INVALID_HANDLE_VALUE:
            self._cached_interfaces = valid_cached
            return readings

        try:
            if_data = _SP_DEVICE_INTERFACE_DATA()
            if_data.cbSize = ctypes.sizeof(_SP_DEVICE_INTERFACE_DATA)
            index = 0
            detail_buf_size = 1028
            detail_buf = ctypes.create_string_buffer(detail_buf_size)
            cb_detail = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6

            while _setupapi.SetupDiEnumDeviceInterfaces(dev_info, None, ctypes.byref(hid_guid), index, ctypes.byref(if_data)):
                index += 1
                ctypes.memset(detail_buf, 0, detail_buf_size)
                struct.pack_into("<I", detail_buf, 0, cb_detail)
                required_size = wintypes.DWORD(0)
                ok = _setupapi.SetupDiGetDeviceInterfaceDetailW(
                    dev_info,
                    ctypes.byref(if_data),
                    detail_buf,
                    detail_buf_size,
                    ctypes.byref(required_size),
                    None,
                )
                if not ok:
                    continue

                raw_wstr = detail_buf.raw[4:]
                device_path = raw_wstr.decode("utf-16-le", errors="ignore").split("\x00", 1)[0]
                if not device_path or "vid_3151" not in device_path.lower():
                    continue
                if device_path.lower() in probed_paths:
                    continue

                reading = self._try_probe_path(device_path)
                if reading is not None:
                    readings.append(reading)
                    probed_paths.add(device_path.lower())
                    valid_cached.append(_CachedVendorInterface(device_path, reading.product_id))
        finally:
            _setupapi.SetupDiDestroyDeviceInfoList(dev_info)

        self._cached_interfaces = valid_cached
        return readings

    @classmethod
    def _try_probe_cached_interface(cls, cached: _CachedVendorInterface) -> Optional[_RawInterfaceReading]:
        handle = _kernel32.CreateFileW(
            cached.device_path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if not handle or handle == INVALID_HANDLE_VALUE:
            return None
        try:
            response = cls._try_read_f7_feature(handle)
            if response is None:
                return None
            return _RawInterfaceReading(cached.product_id, response)
        finally:
            _kernel32.CloseHandle(handle)

    @classmethod
    def _try_probe_path(cls, device_path: str) -> Optional[_RawInterfaceReading]:
        handle = _kernel32.CreateFileW(
            device_path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if not handle or handle == INVALID_HANDLE_VALUE:
            return None
        try:
            attr = _HIDD_ATTRIBUTES()
            attr.Size = ctypes.sizeof(_HIDD_ATTRIBUTES)
            if not _hid.HidD_GetAttributes(handle, ctypes.byref(attr)) or attr.VendorID != cls.VENDOR_ID_ATTACK_SHARK:
                return None

            preparsed = ctypes.c_void_p()
            if not _hid.HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
                return None

            caps = _HIDP_CAPS()
            try:
                caps_status = _hid.HidP_GetCaps(preparsed, ctypes.byref(caps))
            finally:
                _hid.HidD_FreePreparsedData(preparsed)

            if (
                caps_status != HIDP_STATUS_SUCCESS
                or caps.UsagePage != cls.VENDOR_USAGE_PAGE
                or caps.Usage != cls.VENDOR_USAGE
                or caps.FeatureReportByteLength != cls.EXPECTED_FEATURE_LENGTH
            ):
                return None

            response = cls._try_read_f7_feature(handle)
            if response is None:
                return None
            return _RawInterfaceReading(attr.ProductID, response)
        finally:
            _kernel32.CloseHandle(handle)

    @classmethod
    def _try_read_f7_feature(cls, handle: int) -> Optional[bytes]:
        for attempt in range(2):
            query = (ctypes.c_ubyte * cls.EXPECTED_FEATURE_LENGTH)()
            query[0] = 0x00
            query[1] = 0xF7
            if _hid.HidD_SetFeature(handle, query, cls.EXPECTED_FEATURE_LENGTH):
                time.sleep(0.04)
                response = (ctypes.c_ubyte * cls.EXPECTED_FEATURE_LENGTH)()
                response[0] = 0x00
                if _hid.HidD_GetFeature(handle, response, cls.EXPECTED_FEATURE_LENGTH):
                    raw = bytes(response)
                    if cls._has_non_zero_payload(raw):
                        return raw
            if attempt == 0:
                time.sleep(0.05)
        return None
