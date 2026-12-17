from __future__ import annotations

import unittest
from dataclasses import replace
from pathlib import Path

from simulation.pfc_ecn_model import (
    ModelConfig,
    run_all,
    scenarios,
    simulate,
    write_results,
)
from tests.support import local_tempdir


class SimulationTests(unittest.TestCase):
    def test_no_control_scenario_drops_packets(self) -> None:
        result = simulate(scenarios()[0])
        self.assertGreater(result.drop_pct, 0.0)
        self.assertEqual(result.pfc_pause_frames, 0)

    def test_pfc_only_prevents_modeled_drops(self) -> None:
        result = simulate(next(s for s in scenarios() if s.key == "pfc_only"))
        self.assertEqual(result.drop_pct, 0.0)
        self.assertGreater(result.pfc_pause_frames, 0)
        # Overshoot above the 65% XOFF threshold is expected.
        self.assertGreater(result.max_queue_pct, 65.0)

    def test_early_ecn_keeps_a_lower_queue_than_late_ecn(self) -> None:
        early = simulate(next(s for s in scenarios() if s.key == "ecn_early"))
        late = simulate(next(s for s in scenarios() if s.key == "ecn_late"))
        self.assertLess(early.max_queue_pct, late.max_queue_pct)

    def test_results_are_deterministic(self) -> None:
        config = ModelConfig(duration_ms=50.0)
        first = run_all(config)
        second = run_all(config)
        self.assertEqual(first, second)

    def test_write_results_adds_simulation_warning(self) -> None:
        with local_tempdir() as temp_dir:
            write_results(run_all(ModelConfig(duration_ms=50.0)), temp_dir)
            summary = (Path(temp_dir) / "summary.md").read_text(encoding="utf-8")
            self.assertIn("SIMULATION ONLY", summary)
            self.assertTrue((Path(temp_dir) / "scenarios.csv").exists())

    def test_invalid_ecn_thresholds_raise(self) -> None:
        scenario = replace(scenarios()[2], ecn_min_frac=0.6, ecn_max_frac=0.4)
        with self.assertRaises(ValueError):
            simulate(scenario)


if __name__ == "__main__":
    unittest.main()

