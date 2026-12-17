from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .config import RoceHost
from .formatting import md_table
from .models import CounterCheck, CounterSnapshot


COUNTER_ALIASES: dict[str, tuple[str, ...]] = {
    "rx_pause": ("rx_pause", "rx_prio0_pause", "rx_pause_frames"),
    "rx_discards": ("rx_discards", "rx_discards_phy"),
    "rx_out_of_buffer": ("rx_out_of_buffer", "rx_buffer_overrun"),
    "tx_discards": ("tx_discards", "tx_discards_phy"),
    "tx_pause": ("tx_pause", "tx_prio0_pause", "tx_pause_frames"),
}


def parse_counters(text: str) -> dict[str, int]:
    counters: dict[str, int] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip().split()[0] if value.strip() else ""
        try:
            counters[key.strip()] = int(value, 0)
        except ValueError:
            continue
    return counters


def parse_metadata(text: str) -> dict[str, str]:
    metadata: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if key.strip() in {"device", "interface", "timestamp"}:
            metadata[key.strip()] = value
    return metadata


def _lookup(counters: dict[str, int], canonical: str) -> tuple[int | None, str | None]:
    for name in COUNTER_ALIASES.get(canonical, (canonical,)):
        if name in counters:
            return counters[name], name
    return None, None


def snapshot_from_text(
    text: str,
    *,
    device: str,
    interface: str,
    timestamp: str,
    source: str = "",
) -> CounterSnapshot:
    counters = parse_counters(text)
    metadata = parse_metadata(text)
    # Metadata keys may be present in an exported snapshot. Explicit arguments
    # win so the poller's timestamp is attached to a raw ethtool dump.
    device = metadata.get("device", device)
    interface = metadata.get("interface", interface)
    timestamp = metadata.get("timestamp", timestamp)
    return CounterSnapshot(
        device=device,
        interface=interface,
        timestamp=timestamp,
        counters=counters,
        source=source,
    )


def load_snapshot(path: str | Path) -> CounterSnapshot:
    snapshot_path = Path(path)
    text = snapshot_path.read_text(encoding="utf-8")
    return snapshot_from_text(
        text,
        device=snapshot_path.stem,
        interface="unknown",
        timestamp="",
        source=str(snapshot_path),
    )


def evaluate_deltas(
    before: CounterSnapshot,
    after: CounterSnapshot,
    thresholds: dict[str, int],
) -> list[CounterCheck]:
    checks: list[CounterCheck] = []
    for canonical, threshold in thresholds.items():
        before_value, _ = _lookup(before.counters, canonical)
        after_value, _ = _lookup(after.counters, canonical)
        if before_value is None or after_value is None:
            checks.append(
                CounterCheck(
                    device=after.device,
                    interface=after.interface,
                    counter=canonical,
                    before=before_value,
                    after=after_value,
                    delta=None,
                    threshold=threshold,
                    status="missing",
                    alert=False,
                )
            )
            continue
        delta = after_value - before_value
        if delta < 0:
            checks.append(
                CounterCheck(
                    device=after.device,
                    interface=after.interface,
                    counter=canonical,
                    before=before_value,
                    after=after_value,
                    delta=delta,
                    threshold=threshold,
                    status="reset",
                    alert=False,
                )
            )
            continue
        alert = delta > threshold
        checks.append(
            CounterCheck(
                device=after.device,
                interface=after.interface,
                counter=canonical,
                before=before_value,
                after=after_value,
                delta=delta,
                threshold=threshold,
                status="alert" if alert else "ok",
                alert=alert,
            )
        )
    return checks


def run_roce_alert_demo(
    fixtures_dir: str | Path,
    thresholds: dict[str, int],
) -> list[CounterCheck]:
    root = Path(fixtures_dir) / "counters"
    checks: list[CounterCheck] = []
    for host in ("host-a", "host-b"):
        before = load_snapshot(root / f"{host}-t0.txt")
        after = load_snapshot(root / f"{host}-t1.txt")
        checks.extend(evaluate_deltas(before, after, thresholds))
    return checks


def run_roce_alert_real(
    hosts: Iterable[RoceHost],
    thresholds: dict[str, int],
    client: object,
    *,
    interval_seconds: float = 30.0,
) -> list[CounterCheck]:
    checks: list[CounterCheck] = []
    for host in hosts:
        command = f"ethtool -S {host.interface}"
        before_text = client.run(host, command)
        before_time = datetime.now(timezone.utc).isoformat()
        if interval_seconds > 0:
            time.sleep(interval_seconds)
        after_text = client.run(host, command)
        after_time = datetime.now(timezone.utc).isoformat()
        before = snapshot_from_text(
            before_text,
            device=host.name,
            interface=host.interface,
            timestamp=before_time,
            source=f"{host.host}:{host.interface}",
        )
        after = snapshot_from_text(
            after_text,
            device=host.name,
            interface=host.interface,
            timestamp=after_time,
            source=f"{host.host}:{host.interface}",
        )
        checks.extend(evaluate_deltas(before, after, thresholds))
    return checks


def write_roce_report(
    checks: Iterable[CounterCheck],
    path: str | Path,
    *,
    title: str = "RoCE Counter Alert",
    mode_note: str = "",
) -> Path:
    checks = list(checks)
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    alerts = [check for check in checks if check.alert]
    missing = [check for check in checks if check.status == "missing"]
    lines = [f"# {title}", ""]
    if mode_note:
        lines += [f"> {mode_note}", ""]
    lines += [
        "## Summary",
        "",
        f"- Counter checks: **{len(checks)}**",
        f"- Alerts: **{len(alerts)}**",
        f"- Missing counters: **{len(missing)}**",
        "",
        md_table(
            ["Device", "Interface", "Counter", "Before", "After", "Delta", "Threshold", "Status"],
            [
                [
                    c.device,
                    c.interface,
                    c.counter,
                    "-" if c.before is None else c.before,
                    "-" if c.after is None else c.after,
                    "-" if c.delta is None else c.delta,
                    c.threshold,
                    c.status,
                ]
                for c in checks
            ],
        ),
        "",
        "Alerts use `delta > threshold`; a threshold of 0 means any positive "
        "increase is an alert. Counters are cumulative, so this tool always "
        "compares two samples. A negative delta is reported as `reset` and is "
        "not treated as an alert.",
        "",
        "On a real host, sample twice with an interval. `rx_pause` alone is "
        "not proof of a problem: pair it with pause duration, `rx_discards`, "
        "`rx_out_of_buffer`, application throughput and switch-side counters.",
        "",
    ]
    output.write_text("\n".join(lines), encoding="utf-8")
    return output
