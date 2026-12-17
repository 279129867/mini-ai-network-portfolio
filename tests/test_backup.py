from __future__ import annotations

import unittest
from datetime import datetime, timezone
from pathlib import Path

from netops.backup import count_changes, diff_configs, run_backup, write_backup_report
from netops.clients import FixtureClient
from netops.config import Device
from tests.support import local_tempdir


ROOT = Path(__file__).resolve().parents[1]


class BackupTests(unittest.TestCase):
    def test_diff_detects_added_and_removed_lines(self) -> None:
        diff = diff_configs("a\nb\n", "a\nc\nb\n")
        self.assertIn("+c", diff)
        self.assertEqual(count_changes(diff), (1, 0))

    def test_run_backup_initial_then_unchanged(self) -> None:
        device = Device(name="leaf1", host="192.0.2.11")
        client = FixtureClient(
            ROOT / "fixtures",
            {"show running-config": "devices/{device}-after.cfg"},
        )
        with local_tempdir() as temp_dir:
            store = Path(temp_dir) / "store"
            initial = run_backup(
                [device],
                client,
                store,
                now=datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc),
            )
            self.assertEqual(initial[0].status, "initial")
            self.assertEqual(initial[0].added, 0)

            changed = run_backup(
                [device],
                client,
                store,
                now=datetime(2026, 1, 1, 0, 5, 0, tzinfo=timezone.utc),
            )
            self.assertEqual(changed[0].status, "unchanged")
            self.assertEqual(changed[0].added, 0)
            self.assertEqual(changed[0].removed, 0)
            self.assertEqual(changed[0].diff, "")

    def test_seeded_previous_snapshot_is_diffed(self) -> None:
        device = Device(name="leaf1", host="192.0.2.11")
        client = FixtureClient(
            ROOT / "fixtures",
            {"show running-config": "devices/{device}-after.cfg"},
        )
        with local_tempdir() as temp_dir:
            store = Path(temp_dir) / "store"
            before = ROOT / "fixtures" / "devices" / "leaf1-before.cfg"
            target = store / "leaf1" / "20260101T000000Z.cfg"
            target.parent.mkdir(parents=True)
            target.write_text(before.read_text(encoding="utf-8"), encoding="utf-8")
            results = run_backup(
                [device],
                client,
                store,
                now=datetime(2026, 1, 1, 0, 5, 0, tzinfo=timezone.utc),
            )
            self.assertEqual(results[0].status, "changed")
            report = write_backup_report(
                results,
                Path(temp_dir) / "report.md",
                mode_note="TEST",
            )
            self.assertIn("vxlan flood vtep 10.255.0.2", report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
