from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a netops configuration file is invalid or incomplete."""


@dataclass
class Device:
    name: str
    host: str
    port: int = 22
    username: str = "netops"
    device_type: str = "arista_eos"
    expected_speed: str = "10G"
    password_env: str | None = None
    ssh_key: str | None = None


@dataclass
class RoceHost:
    name: str
    host: str
    interface: str
    port: int = 22
    username: str = "lab"
    password_env: str | None = None
    ssh_key: str | None = None


@dataclass
class AppConfig:
    devices: list[Device] = field(default_factory=list)
    roce_hosts: list[RoceHost] = field(default_factory=list)
    thresholds: dict[str, int] = field(default_factory=dict)
    inspection_max_temp_c: float = 70.0
    inspection_min_rx_dbm: float = -10.0


def _require_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{field_name} must be a non-empty string")
    return value.strip()


def load_config(path: str | Path) -> AppConfig:
    """Load the JSON configuration used by real Netmiko/SSH mode."""
    config_path = Path(path)
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"config not found: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config is not valid JSON: {config_path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigError("top-level config must be a JSON object")

    devices: list[Device] = []
    for index, item in enumerate(raw.get("devices", [])):
        if not isinstance(item, dict):
            raise ConfigError(f"devices[{index}] must be an object")
        name = _require_str(item.get("name"), f"devices[{index}].name")
        host = _require_str(item.get("host"), f"devices[{index}].host")
        try:
            devices.append(Device(**item))
        except TypeError as exc:
            raise ConfigError(f"devices[{index}] has an unknown field") from exc
        if not host:
            raise ConfigError(f"devices[{index}] host is empty")
        if not name:
            raise ConfigError(f"devices[{index}] name is empty")

    roce_hosts: list[RoceHost] = []
    for index, item in enumerate(raw.get("roce_hosts", [])):
        if not isinstance(item, dict):
            raise ConfigError(f"roce_hosts[{index}] must be an object")
        _require_str(item.get("name"), f"roce_hosts[{index}].name")
        _require_str(item.get("host"), f"roce_hosts[{index}].host")
        _require_str(item.get("interface"), f"roce_hosts[{index}].interface")
        try:
            roce_hosts.append(RoceHost(**item))
        except TypeError as exc:
            raise ConfigError(f"roce_hosts[{index}] has an unknown field") from exc

    thresholds: dict[str, int] = {}
    for key, value in raw.get("thresholds", {}).items():
        if not isinstance(key, str) or not isinstance(value, int) or value < 0:
            raise ConfigError("thresholds must map string names to non-negative integers")
        thresholds[key] = value

    inspection = raw.get("inspection", {})
    if not isinstance(inspection, dict):
        raise ConfigError("inspection must be an object")

    return AppConfig(
        devices=devices,
        roce_hosts=roce_hosts,
        thresholds=thresholds,
        inspection_max_temp_c=float(inspection.get("max_temp_c", 70.0)),
        inspection_min_rx_dbm=float(inspection.get("min_rx_power_dbm", -10.0)),
    )


def get_secret(env_name: str | None, *, label: str = "password") -> str | None:
    """Read a secret from an explicitly named environment variable."""
    if not env_name:
        return None
    value = os.environ.get(env_name)
    if value is None:
        raise ConfigError(f"environment variable {env_name} is not set (needed for {label})")
    return value

