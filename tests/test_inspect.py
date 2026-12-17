from __future__ import annotations

import unittest
from pathlib import Path

from netops.inspect import analyze_ports, parse_interface_status, parse_transceiver


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "interfaces"


class InspectionTests(unittest.TestCase):
    def test_parse_interface_status(self) -> None:
        interfaces = parse_interface_status((FIXTURES / "leaf1-status.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(interfaces), 5)
        first = interfaces[0]
        self.assertEqual(first.name, "Ethernet1")
        self.assertEqual(first.description, "leaf1-spine1")
        self.assertEqual(first.status, "connected")
        self.assertEqual(first.speed, "10G")
        self.assertEqual(interfaces[3].status, "notconnect")

    def test_parse_transceiver(self) -> None:
        transceivers = parse_transceiver(
            (FIXTURES / "leaf1-transceiver.txt").read_text(encoding="utf-8")
        )
        self.assertEqual(len(transceivers), 5)
        self.assertEqual(transceivers[0].vendor, "Arista")
        self.assertAlmostEqual(transceivers[3].temperature_c or 0, 75.8)
        self.assertAlmostEqual(transceivers[3].rx_power_dbm or 0, -12.4)
        self.assertIsNone(transceivers[4].temperature_c)

    def test_faulty_port_generates_alerts(self) -> None:
        interfaces = parse_interface_status((FIXTURES / "leaf1-status.txt").read_text(encoding="utf-8"))
        transceivers = parse_transceiver(
            (FIXTURES / "leaf1-transceiver.txt").read_text(encoding="utf-8")
        )
        checks = analyze_ports("leaf1", interfaces, transceivers)
        by_port = {check.port: check for check in checks}
        self.assertTrue(by_port["Ethernet1"].alerts == [])
        self.assertIn("status=notconnect", by_port["Ethernet4"].alerts[0])
        self.assertTrue(any("temp=" in alert for alert in by_port["Ethernet4"].alerts))
        self.assertTrue(any("rx=" in alert for alert in by_port["Ethernet4"].alerts))
        self.assertTrue(any("speed=" in alert for alert in by_port["Ethernet5"].alerts))

    def test_healthy_leaf_has_no_alerts(self) -> None:
        interfaces = parse_interface_status((FIXTURES / "leaf2-status.txt").read_text(encoding="utf-8"))
        transceivers = parse_transceiver(
            (FIXTURES / "leaf2-transceiver.txt").read_text(encoding="utf-8")
        )
        checks = analyze_ports("leaf2", interfaces, transceivers)
        self.assertTrue(all(not check.alerts for check in checks))


if __name__ == "__main__":
    unittest.main()

