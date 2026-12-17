from __future__ import annotations

import unittest
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - optional dependency
    yaml = None


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab" / "containerlab"


@unittest.skipUnless(yaml is not None, "PyYAML is needed to validate lab YAML")
class NetworkLabTests(unittest.TestCase):
    def test_spine_leaf_yaml_references_existing_configs(self) -> None:
        data = yaml.safe_load((LAB / "spine-leaf.clab.yml").read_text(encoding="utf-8"))
        nodes = data["topology"]["nodes"]
        self.assertEqual(set(nodes), {"spine1", "spine2", "leaf1", "leaf2", "host1", "host2"})
        for name in ("spine1", "spine2", "leaf1", "leaf2"):
            startup = data["topology"]["nodes"][name]["startup-config"]
            self.assertTrue((LAB / startup).exists(), f"{name}: {startup}")
        self.assertEqual(len(data["topology"]["links"]), 6)

    def test_mlag_yaml_references_existing_configs(self) -> None:
        data = yaml.safe_load((LAB / "mlag" / "mlag.clab.yml").read_text(encoding="utf-8"))
        nodes = data["topology"]["nodes"]
        self.assertEqual(set(nodes), {"leaf-a", "leaf-b"})
        for name in nodes:
            startup = data["topology"]["nodes"][name]["startup-config"]
            self.assertTrue((LAB / "mlag" / startup).exists())
        self.assertEqual(len(data["topology"]["links"]), 1)

    def test_vxlan_and_evpn_stanzas_are_present(self) -> None:
        for name in ("leaf1", "leaf2"):
            config = (LAB / "configs" / f"{name}.cfg").read_text(encoding="utf-8")
            self.assertIn("vxlan vlan 10 vni 10010", config)
            self.assertIn("router bgp 65000", config)
            self.assertIn("route-target both 65000:10", config)
            self.assertIn("vxlan flood vtep", config)


if __name__ == "__main__":
    unittest.main()

