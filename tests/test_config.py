from __future__ import annotations

import unittest
from pathlib import Path

from netops.config import ConfigError, load_config


ROOT = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def test_example_config_loads(self) -> None:
        config = load_config(ROOT / "config" / "netops.example.json")
        self.assertEqual([device.name for device in config.devices], ["leaf1", "leaf2"])
        self.assertEqual([host.name for host in config.roce_hosts], ["host-a", "host-b"])
        self.assertEqual(config.thresholds["rx_pause"], 1000)
        self.assertEqual(config.inspection_max_temp_c, 70.0)

    def test_missing_config_raises(self) -> None:
        with self.assertRaises(ConfigError):
            load_config(ROOT / "config" / "does-not-exist.json")


if __name__ == "__main__":
    unittest.main()

