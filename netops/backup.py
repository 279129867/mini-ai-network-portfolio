from __future__ import annotations

import difflib
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .config import Device
from .formatting import md_table
from .models import BackupResult


def normalize_config(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.rstrip() + "\n"


def diff_configs(
    previous: str,
    current: str,
    *,
    previous_label: str = "previous",
    current_label: str = "current",
) -> str:
    """Return a unified diff, or an empty string when the configs match."""
    previous_lines = normalize_config(previous).splitlines()
    current_lines = normalize_config(current).splitlines()
    lines = list(
        difflib.unified_diff(
            previous_lines,
            current_lines,
            fromfile=previous_label,
            tofile=current_label,
            lineterm="",
            n=3,
        )
    )
    return "\n".join(lines)


def count_changes(diff: str) -> tuple[int, int]:
    """Count added and removed lines in a unified diff."""
    added = 0
    removed = 0
    for line in diff.splitlines():
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            added += 1
        elif line.startswith("-"):
            removed += 1
    return added, removed


def run_backup(
    devices: Iterable[Device],
    client: object,
    store_dir: str | Path,
    *,
    now: datetime | None = None,
) -> list[BackupResult]:
    """Fetch, store and diff running configs.

    The caller supplies the client so the same logic works with a real
    Netmiko connection and with the deterministic fixture client.
    """
    store_path = Path(store_dir)
    store_path.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime(
        "%Y%m%dT%H%M%SZ"
    )
    results: list[BackupResult] = []

    for device in devices:
        current = normalize_config(client.send_command(device, "show running-config"))
        device_dir = store_path / device.name
        device_dir.mkdir(parents=True, exist_ok=True)

        previous_files = sorted(device_dir.glob("*.cfg"))
        previous_file = previous_files[-1] if previous_files else None
        previous = (
            normalize_config(previous_file.read_text(encoding="utf-8"))
            if previous_file
            else None
        )

        current_file = device_dir / f"{stamp}.cfg"
        current_file.write_text(current, encoding="utf-8")

        if previous is None:
            diff = ""
            status = "initial"
            added = removed = 0
        else:
            diff = diff_configs(
                previous,
                current,
                previous_label=previous_file.name if previous_file else "previous",
                current_label=current_file.name,
            )
            added, removed = count_changes(diff)
            status = "changed" if diff else "unchanged"

        results.append(
            BackupResult(
                device=device.name,
                status=status,
                previous_file=previous_file.name if previous_file else None,
                current_file=current_file.name,
                diff=diff,
                added=added,
                removed=removed,
            )
        )

    return results


def write_backup_report(
    results: Iterable[BackupResult],
    path: str | Path,
    *,
    title: str = "Config Backup & Diff",
    mode_note: str = "",
) -> Path:
    results = list(results)
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {title}", ""]
    if mode_note:
        lines += [f"> {mode_note}", ""]
    lines += [
        "## Summary",
        "",
        md_table(
            ["Device", "Status", "Added", "Removed", "Previous", "Current"],
            [
                [
                    r.device,
                    r.status,
                    r.added,
                    r.removed,
                    r.previous_file or "-",
                    r.current_file,
                ]
                for r in results
            ],
        ),
        "",
    ]

    changed = [r for r in results if r.status == "changed"]
    initial = [r for r in results if r.status == "initial"]
    if not changed:
        lines += ["No configuration changes detected.", ""]
    if initial:
        lines += [
            "Initial snapshots created: " + ", ".join(r.device for r in initial),
            "",
        ]

    for result in results:
        lines += [f"## {result.device}", ""]
        if result.status == "changed":
            lines += [
                f"Previous snapshot: `{result.previous_file}`  ",
                f"Current snapshot: `{result.current_file}`  ",
                f"Added: {result.added}, removed: {result.removed}",
                "",
                "```diff",
                result.diff,
                "```",
                "",
            ]
        elif result.status == "initial":
            lines += ["First snapshot; no previous baseline to compare.", ""]
        else:
            lines += ["No textual change from the previous snapshot.", ""]

    lines += [
        "---",
        "",
        "This report compares text only. It does not validate whether the "
        "configuration is semantically correct or safe to deploy.",
        "",
    ]
    output.write_text("\n".join(lines), encoding="utf-8")
    return output

