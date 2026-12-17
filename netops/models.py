from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class BackupResult:
    device: str
    status: str
    previous_file: str | None
    current_file: str
    diff: str
    added: int
    removed: int


@dataclass
class InterfaceInfo:
    name: str
    description: str
    status: str
    vlan: str
    duplex: str
    speed: str
    media_type: str


@dataclass
class TransceiverInfo:
    interface: str
    media_type: str
    vendor: str
    serial: str
    temperature_c: float | None
    tx_power_dbm: float | None
    rx_power_dbm: float | None


@dataclass
class PortCheck:
    device: str
    port: str
    description: str
    status: str
    speed: str
    media_type: str
    temperature_c: float | None
    rx_power_dbm: float | None
    alerts: list[str] = field(default_factory=list)


@dataclass
class CounterSnapshot:
    device: str
    interface: str
    timestamp: str
    counters: dict[str, int]
    source: str = ""


@dataclass
class CounterCheck:
    device: str
    interface: str
    counter: str
    before: int | None
    after: int | None
    delta: int | None
    threshold: int
    status: str
    alert: bool

