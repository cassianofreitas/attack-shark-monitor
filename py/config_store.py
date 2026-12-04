from __future__ import annotations

import os
import winreg
from datetime import datetime
from typing import Optional


class AppConfig:
    def __init__(self) -> None:
        self._offset_from_right: int = 320
        self._locked: bool = False
        self._poll_seconds: int = 15
        self._monitor_device_name: str = ""
        self._avoid_overlap: bool = True
        self._battery_led_alert: bool = True
        self._saved_led_param: str = ""

    @property
    def offset_from_right(self) -> int:
        return self._offset_from_right

    @offset_from_right.setter
    def offset_from_right(self, value: int) -> None:
        self._offset_from_right = 0 if value < 0 else int(value)

    @property
    def locked(self) -> bool:
        return self._locked

    @locked.setter
    def locked(self, value: bool) -> None:
        self._locked = bool(value)

    @property
    def poll_seconds(self) -> int:
        return self._poll_seconds

    @poll_seconds.setter
    def poll_seconds(self, value: int) -> None:
        v = int(value)
        if v < 3:
            self._poll_seconds = 3
        elif v > 300:
            self._poll_seconds = 300
        else:
            self._poll_seconds = v

    @property
    def monitor_device_name(self) -> str:
        return self._monitor_device_name

    @monitor_device_name.setter
    def monitor_device_name(self, value: Optional[str]) -> None:
        self._monitor_device_name = value if value is not None else ""

    @property
    def avoid_overlap(self) -> bool:
        return self._avoid_overlap

    @avoid_overlap.setter
    def avoid_overlap(self, value: bool) -> None:
        self._avoid_overlap = bool(value)

    @property
    def battery_led_alert(self) -> bool:
        return self._battery_led_alert

    @battery_led_alert.setter
    def battery_led_alert(self, value: bool) -> None:
        self._battery_led_alert = bool(value)

    @property
    def saved_led_param(self) -> str:
        return self._saved_led_param

    @saved_led_param.setter
    def saved_led_param(self, value: Optional[str]) -> None:
        self._saved_led_param = value if value is not None else ""


def _parse_bool(val: str) -> Optional[bool]:
    low = val.strip().lower()
    if low == "true":
        return True
    if low == "false":
        return False
    return None


class ConfigStore:
    PERSONALIZE_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"

    @staticmethod
    def get_config_file_path() -> str:
        app_data = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
        return os.path.join(app_data, "AttackSharkMonitor", "config.ini")

    @classmethod
    def load(cls) -> AppConfig:
        return cls.load_from_path(cls.get_config_file_path())

    @staticmethod
    def load_from_path(path: Optional[str]) -> AppConfig:
        cfg = AppConfig()
        try:
            if not path or not os.path.isfile(path):
                return cfg

            with open(path, "r", encoding="utf-8-sig") as f:
                lines = f.read().splitlines()

            for line in lines:
                if not line:
                    continue
                eq = line.find("=")
                if eq <= 0:
                    continue

                key = line[:eq].strip()
                val = line[eq + 1 :].strip()
                low_key = key.lower()

                if low_key == "offsetfromright":
                    try:
                        cfg.offset_from_right = int(val)
                    except ValueError:
                        pass
                elif low_key == "locked":
                    b = _parse_bool(val)
                    if b is not None:
                        cfg.locked = b
                elif low_key == "pollseconds":
                    try:
                        cfg.poll_seconds = int(val)
                    except ValueError:
                        pass
                elif low_key == "monitordevicename":
                    cfg.monitor_device_name = val
                elif low_key == "avoidoverlap":
                    b = _parse_bool(val)
                    if b is not None:
                        cfg.avoid_overlap = b
                elif low_key == "batteryledalert":
                    b = _parse_bool(val)
                    if b is not None:
                        cfg.battery_led_alert = b
                elif low_key == "savedledparam":
                    cfg.saved_led_param = val
        except Exception:
            pass

        return cfg

    @classmethod
    def save(cls, cfg: Optional[AppConfig]) -> None:
        cls.save_to_path(cfg, cls.get_config_file_path())

    @staticmethod
    def save_to_path(cfg: Optional[AppConfig], path: Optional[str]) -> None:
        if cfg is None or not path:
            return

        tmp_path = path + ".tmp"
        try:
            parent = os.path.dirname(path)
            if parent and not os.path.isdir(parent):
                os.makedirs(parent, exist_ok=True)

            lines = [
                f"OffsetFromRight={cfg.offset_from_right}",
                f"Locked={cfg.locked}",
                f"PollSeconds={cfg.poll_seconds}",
                f"MonitorDeviceName={cfg.monitor_device_name or ''}",
                f"AvoidOverlap={cfg.avoid_overlap}",
                f"BatteryLedAlert={cfg.battery_led_alert}",
                f"SavedLedParam={cfg.saved_led_param or ''}",
            ]
            content = "\r\n".join(lines) + "\r\n"

            with open(tmp_path, "w", encoding="utf-8", newline="") as f:
                f.write(content)

            os.replace(tmp_path, path)
        except Exception:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    @classmethod
    def is_system_dark_mode(cls) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.PERSONALIZE_KEY_PATH, 0, winreg.KEY_READ) as key:
                val, reg_type = winreg.QueryValueEx(key, "SystemUsesLightTheme")
                if isinstance(val, int):
                    return val == 0
        except Exception:
            pass
        return True

    @classmethod
    def log_error(cls, source: str, detail: str) -> None:
        try:
            cfg_dir = os.path.dirname(cls.get_config_file_path())
            if cfg_dir and not os.path.isdir(cfg_dir):
                os.makedirs(cfg_dir, exist_ok=True)
            log_path = os.path.join(cfg_dir, "error.log")
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            entry = f"[{ts}] {source or 'ConfigStore'}: {detail or '(no error details)'}\n"
            with open(log_path, "a", encoding="utf-8", newline="") as f:
                f.write(entry)
        except Exception:
            pass
