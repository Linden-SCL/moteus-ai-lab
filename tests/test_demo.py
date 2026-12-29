import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.analysis.step import measure
from backend.experiments.position_step import StepPlan, run_step
from backend.storage import RunStore


class DemoTests(unittest.TestCase):
    def test_known_overshoot(self):
        run = run_step(StepPlan())
        expected = 100 * math.exp(-math.pi / math.sqrt(3))
        self.assertAlmostEqual(expected, run["metrics"]["overshoot_pct"], places=2)
        self.assertEqual(len(run["time_ms"]), 1001)
        self.assertEqual(run["source"], "demo")
        self.assertGreater(run["metrics"]["settling_ms"], run["metrics"]["rise_ms"])

    def test_monotone_response(self):
        for zeta in [1, 1.5, 2]:
            run = run_step(StepPlan(damping=zeta))
            self.assertEqual(run["metrics"]["overshoot_pct"], 0)
            self.assertEqual(run["position_deg"][0], 0)

    def test_short_final_interval_is_unsettled(self):
        self.assertIsNone(measure([0, 1, 50], [0, 10, 10], 10)["settling_ms"])
        self.assertIsNone(run_step(StepPlan(natural_hz=1, damping=0.05))["metrics"]["settling_ms"])

    def test_invalid_parameters(self):
        for damping in [0, -1, 2.5, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                StepPlan(damping=damping)

    def test_history(self):
        with TemporaryDirectory() as directory:
            store = RunStore(Path(directory) / "test.sqlite3")
            run = run_step(StepPlan())
            store.save(run)
            self.assertEqual(store.get(run["id"]), run)
            self.assertNotIn("time_ms", store.recent()[0])
            self.assertIsNone(store.get("unknown"))
