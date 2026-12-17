from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from .config import Device
from .formatting import md_table
from .models import InterfaceInfo, PortCheck, TransceiverInfo


_STATUS_RE = re.compile(
    r"^(?P<port>\S+)\s+"
    r"(?P<description>.*?)\s+"
    r"(?P<status>connected|notconnect|disabled|errdisabled|inactive|monitoring)\s+"
    r"(?P<vlan>\S+)\s+"
    r"(?P<duplex>\S+)\s+"
    r"(?P<speed>\S+)\s*"
    r"(?P<media>.*)$"
)


def _optional_float(value: str) -> float | None:
    if value.strip().upper() in {"N/A", "NA", "-", ""}:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def parse_interface_status(text: str) -> list[InterfaceInfo]:
    """Parse the normalized output of ``show interfaces status``.

    The parser intentionally targets the stable columns used in the lab
    fixtures. Vendor output can gain columns between EOS releases; check the
    parser against your device's output before relying on real mode.
    """
    interfaces: list[InterfaceInfo] = []
    for line in text.splitlines():
        match = _STATUS_RE.match(line.strip())
        if not match:
            continue
        interfaces.append(
            InterfaceInfo(
                name=match.group("port"),
                description=match.group("description").strip(),
                status=match.group("status"),
                vlan=match.group("vlan"),
                duplex=match.group("duplex"),
                speed=match.group("speed"),
                media_type=match.group("media").strip(),
            )
        )
    return interfaces


def parse_transceiver(text: str) -> list[TransceiverInfo]:
    """Parse a normalized transceiver table.

    Expected header:
    ``Interface Type Vendor Serial Temp(C) TxPower(dBm) RxPower(dBm)``
    """
    transceivers: list[TransceiverInfo] = []
    header_seen = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lower = line.lower()
        if "interface" in lower and "type" in lower and "temp" in lower:
            header_seen = True
            continue
        if not header_seen:
            continue
        if set(line) <= {"-", "+", "=", " "}:
            continue
        parts = line.split()
        if len(parts) < 7:
            continue
        transceivers.append(
            TransceiverInfo(
                interface=parts[0],
                media_type=parts[1],
                vendor=parts[2],
                serial=parts[3],
                temperature_c=_optional_float(parts[4]),
                tx_power_dbm=_optional_float(parts[5]),
                rx_power_dbm=_optional_float(parts[6]),
            )
        )
    return transceivers


def analyze_ports(
    device_name: str,
    interfaces: Iterable[InterfaceInfo],
    transceivers: Iterable[TransceiverInfo],
    *,
    expected_speed: str = "10G",
    max_temp_c: float = 70.0,
    min_rx_power_dbm: float = -10.0,
) -> list[PortCheck]:
    transceiver_map = {item.interface: item for item in transceivers}
    checks: list[PortCheck] = []
    for interface in interfaces:
        optical = transceiver_map.get(interface.name)
        alerts: list[str] = []
        if interface.status != "connected":
            alerts.append(f"status={interface.status}")
        elif interface.speed != expected_speed:
            alerts.append(f"speed={interface.speed}, expected {expected_speed}")
        if optical and optical.temperature_c is not None and optical.temperature_c > max_temp_c:
            alerts.append(f"temp={optical.temperature_c:.1f}C > {max_temp_c:.1f}C")
        if (
            optical
            and optical.rx_power_dbm is not None
            and optical.rx_power_dbm < min_rx_power_dbm
        ):
            alerts.append(
                f"rx={optical.rx_power_dbm:.1f}dBm < {min_rx_power_dbm:.1f}dBm"
            )
        checks.append(
            PortCheck(
                device=device_name,
                port=interface.name,
                description=interface.description,
                status=interface.status,
                speed=interface.speed,
                media_type=optical.media_type if optical else interface.media_type,
                temperature_c=optical.temperature_c if optical else None,
                rx_power_dbm=optical.rx_power_dbm if optical else None,
                alerts=alerts,
            )
        )
    return checks


def collect_inspection(
    devices: Iterable[Device],
    client: object,
    *,
    max_temp_c: float = 70.0,
    min_rx_power_dbm: float = -10.0,
) -> list[PortCheck]:
    checks: list[PortCheck] = []
    for device in devices:
        status_text = client.send_command(device, "show interfaces status")
        transceiver_text = client.send_command(device, "show interfaces transceiver")
        interfaces = parse_interface_status(status_text)
        transceivers = parse_transceiver(transceiver_text)
        checks.extend(
            analyze_ports(
                device.name,
                interfaces,
                transceivers,
                expected_speed=device.expected_speed,
                max_temp_c=max_temp_c,
                min_rx_power_dbm=min_rx_power_dbm,
            )
        )
    return checks


def write_inspection_report(
    checks: Iterable[PortCheck],
    path: str | Path,
    *,
    title: str = "Port & Transceiver Inspection",
    mode_note: str = "",
) -> Path:
    checks = list(checks)
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    alerts = [check for check in checks if check.alerts]
    lines = [f"# {title}", ""]
    if mode_note:
        lines += [f"> {mode_note}", ""]
    lines += [
        "## Summary",
        "",
        f"- Interfaces inspected: **{len(checks)}**",
        f"- Interfaces with at least one alert: **{len(alerts)}**",
        "",
    ]
    if not checks:
        lines += ["No interfaces parsed. Check the command output and parser.", ""]
    else:
        lines += [
            "## Interface status",
            "",
            md_table(
                [
                    "Device",
                    "Port",
                    "Description",
                    "Status",
                    "Speed",
                    "Media",
                    "Temp(C)",
                    "Rx(dBm)",
                    "Alerts",
                ],
                [
                    [
                        c.device,
                        c.port,
                        c.description,
                        c.status,
                        c.speed,
                        c.media_type,
                        "-" if c.temperature_c is None else f"{c.temperature_c:.1f}",
                        "-" if c.rx_power_dbm is None else f"{c.rx_power_dbm:.1f}",
                        "; ".join(c.alerts) if c.alerts else "OK",
                    ]
                    for c in checks
                ],
            ),
            "",
        ]
    lines += [
        "---",
        "",
        "Thresholds: expected speed is per device; temperature and Rx-power "
        "limits are configurable. A port that is intentionally unused will "
        "still appear as an alert; review the inventory before raising tickets.",
        "",
    ]
    output.write_text("\n".join(lines), encoding="utf-8")
    return output

