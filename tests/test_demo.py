from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from netops.cli import main
from netops.demo import run_demo
from tests.support import local_tempdir


class DemoTests(unittest.TestCase):
    def test_run_demo_generates_all_reports(self) -> None:
        with local_tempdir() as temp_dir:
            paths = run_demo(temp_dir)
            for path in paths.values():
                self.assertTrue(path.exists(), path)
            backup = paths["backup"].read_text(encoding="utf-8")
            self.assertIn("vxlan flood vtep 10.255.0.2", backup)
            self.assertIn("DEMO FIXTURE DATA", backup)
            self.assertIn("Ethernet4", paths["inspection"].read_text(encoding="utf-8"))
            self.assertIn("host-a", paths["roce"].read_text(encoding="utf-8"))
            self.assertIn("DEMO", paths["index"].read_text(encoding="utf-8"))

    def test_cli_demo_returns_zero(self) -> None:
        with local_tempdir() as temp_dir:
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["demo", "--report-dir", str(temp_dir)])
            self.assertEqual(code, 0)
            self.assertIn("NOT hardware measurements", out.getvalue())
            self.assertTrue((Path(temp_dir) / "index.md").exists())

    def test_cli_roce_fail_on_alert_returns_one(self) -> None:
        with local_tempdir() as temp_dir:
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(
                    ["roce-alert", "--demo", "--fail-on-alert", "--report-dir", str(temp_dir)]
                )
            self.assertEqual(code, 1)
            self.assertIn("alerts: 4", out.getvalue())


if __name__ == "__main__":
    unittest.main()
