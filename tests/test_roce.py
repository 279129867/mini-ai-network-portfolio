from __future__ import annotations

import unittest
from pathlib import Path

from netops.roce import (
    evaluate_deltas,
    load_snapshot,
    parse_counters,
    parse_metadata,
    run_roce_alert_demo,
)


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "counters"
THRESHOLDS = {
    "rx_pause": 1000,
    "rx_discards": 0,
    "rx_out_of_buffer": 10,
    "tx_discards": 0,
    "tx_pause": 0,
}


class RoceTests(unittest.TestCase):
    def test_parse_counters_and_metadata(self) -> None:
        text = "device: host-a\nrx_pause: 12\nrx_discards: 0\n"
        self.assertEqual(parse_counters(text), {"rx_pause": 12, "rx_discards": 0})
        self.assertEqual(parse_metadata(text), {"device": "host-a"})

    def test_load_snapshot_uses_metadata(self) -> None:
        snapshot = load_snapshot(FIXTURES / "host-a-t0.txt")
        self.assertEqual(snapshot.device, "host-a")
        self.assertEqual(snapshot.interface, "ens3f0")
        self.assertEqual(snapshot.timestamp, "2026-01-01T00:00:00Z")
        self.assertEqual(snapshot.counters["rx_pause"], 1200)

    def test_alerts_and_missing_counters(self) -> None:
        before = load_snapshot(FIXTURES / "host-a-t0.txt")
        after = load_snapshot(FIXTURES / "host-a-t1.txt")
        checks = evaluate_deltas(before, after, THRESHOLDS)
        by_name = {check.counter: check for check in checks}
        self.assertTrue(by_name["rx_pause"].alert)
        self.assertEqual(by_name["rx_pause"].delta, 7000)
        self.assertTrue(by_name["rx_discards"].alert)
        self.assertTrue(by_name["rx_out_of_buffer"].alert)
        self.assertTrue(by_name["tx_discards"].alert)

        missing = evaluate_deltas(before, after, {"ecn_marked": 0})
        self.assertEqual(missing[0].status, "missing")
        self.assertFalse(missing[0].alert)

    def test_demo_host_b_has_no_alerts(self) -> None:
        checks = run_roce_alert_demo(ROOT / "fixtures", THRESHOLDS)
        host_b = [check for check in checks if check.device == "host-b"]
        self.assertEqual(len(host_b), 5)
        self.assertTrue(all(not check.alert for check in host_b))
        host_a = [check for check in checks if check.device == "host-a"]
        self.assertEqual(sum(1 for check in host_a if check.alert), 4)


if __name__ == "__main__":
    unittest.main()

