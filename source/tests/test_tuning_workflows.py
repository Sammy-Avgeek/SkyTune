import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, sim
from trimline_tuning import CPU_PATHS, GPU_PATHS, sample_readout
from trimline_flights import FlightTests


class TuningWorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.roaming = self.root / "Roaming"
        folder = self.roaming / "Microsoft Flight Simulator 2024"
        folder.mkdir(parents=True)
        self.config = folder / "UserCfg.opt"
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2024.opt"), self.config)
        self.original = self.config.read_bytes()
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.roaming), "LOCALAPPDATA": str(self.root / "Local")}))
        self.enterContext(patch.object(sim, "sim_running", return_value=False))
        self.engine = self.new_engine()

    def new_engine(self):
        engine = TrimlineEngine()
        engine.hardware = dict(sim.DEMO_HW)
        return engine

    def preview(self, **options):
        return self.engine.preview(str(self.config), "Balanced", **options)

    def baseline(self, **options):
        values = dict(name="Heathrow baseline", aircraft="A320neo", scenario="EGLL 27L · overcast · cockpit view", notes="",
                      readout="40 FPS, Limited by MainThread, MainThread 25 ms, GPU 20 ms")
        values.update(options)
        return self.engine.flight_save(str(self.config), **values)

    def apply_cpu_change(self):
        review = self.preview(readout="40 FPS, Limited by MainThread, MainThread 25 ms, GPU 15 ms")
        self.engine.apply(review["token"])

    def test_cpu_evidence_reduces_lod_without_changing_gpu_quality(self):
        before = sim.UserCfg.load(self.config)
        review = self.preview(readout="32 FPS, Limited by MainThread, MainThread 30 ms, GPU 15 ms")
        self.assertEqual(review["context"]["focus"], "CPU")
        after = self.engine.settings_review.after
        self.assertLess(float(after.get("Graphics/Terrain/LoDFactor")), float(before.get("Graphics/Terrain/LoDFactor")))
        for key in GPU_PATHS | {"Graphics/Texture/Quality"}:
            self.assertEqual(after.get(key), before.get(key), key)
        self.assertTrue(all(row["explanation"] and row["workload"] for row in review["changes"]))
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_gpu_evidence_preserves_cpu_distances_and_texture_resolution(self):
        before = sim.UserCfg.load(self.config)
        review = self.preview(readout="32 FPS, Limited by Graphics Queue, MainThread 15 ms, GPU 30 ms")
        self.assertEqual(review["context"]["focus"], "GPU")
        after = self.engine.settings_review.after
        for key in CPU_PATHS | {"Graphics/Texture/Quality"}:
            self.assertEqual(after.get(key), before.get(key), key)
        self.assertLess(float(after.get("Graphics/VolumetricClouds/Quality")), float(before.get("Graphics/VolumetricClouds/Quality")))

    def test_current_cap_and_render_scaling_are_kept_unless_cap_is_selected(self):
        config = sim.UserCfg.load(self.config)
        config.set("Video/FrameLimiter", "67")
        if "Video/PrimaryScaling" in config.index:
            config.set("Video/PrimaryScaling", "0.800000")
        config.save(self.config)
        self.preview()
        after = self.engine.settings_review.after
        self.assertEqual(after.get("Video/FrameLimiter"), "67")
        self.assertEqual(after.get("Video/PrimaryScaling"), config.get("Video/PrimaryScaling"))
        self.preview(frame_cap="60")
        self.assertEqual(self.engine.settings_review.after.get("Video/FrameLimiter"), "60")
        with self.assertRaises(ValueError): self.preview(frame_cap="500")

    def test_flight_scenario_changes_preview_and_keeps_explicit_traffic(self):
        self.engine.save_preferences({"traffic": "High"})
        self.preview(scenario="Busy airport")
        after = self.engine.settings_review.after
        self.assertLessEqual(float(after.get("Graphics/ObjectsLoD/LoDFactor")), 1)
        for key, _label, _tip in sim.TRAFFIC_CATS:
            if key in after.index: self.assertEqual(after.get(key), "2")
        with self.assertRaises(ValueError): self.preview(scenario="unknown")

    def test_contradictory_or_repeated_readouts_do_not_produce_targeted_changes(self):
        review = self.preview(readout="40 FPS, Limited by MainThread, MainThread 15 ms, GPU 30 ms")
        self.assertEqual(review["context"]["focus"], "")
        self.assertIn("different directions", review["context"]["note"])
        for text in ("40 FPS, CPU 20 ms; 45 FPS, CPU 18 ms", "CPU 20 ms, CPU 25 ms", "text with no sample"):
            with self.subTest(text=text), self.assertRaises(ValueError): sample_readout(text)

    def test_creator_setup_cannot_be_silently_reinterpreted(self):
        with self.assertRaisesRegex(ValueError, "published values"):
            self.preview(creator="dazza-msfs24", scenario="Busy airport")
        self.assertEqual(self.config.read_bytes(), self.original)
        config = sim.UserCfg.load(self.config)
        config.set("Video/FrameLimiter", "67")
        config.save(self.config)
        self.preview(creator="easyjet-su7")
        self.assertEqual(self.engine.settings_review.after.get("Video/FrameLimiter"), "67")

    def test_guided_test_survives_restart_then_pairs_samples(self):
        baseline = self.baseline()
        started = self.engine.trial_start(str(self.config), baseline["id"])
        self.assertTrue(started["active"])
        self.assertFalse(started["can_finish"])
        self.assertTrue(self.new_engine().trial_status(str(self.config))["active"])
        self.apply_cpu_change()
        with self.assertRaisesRegex(ValueError, "Confirm"):
            self.engine.trial_finish(str(self.config), "50 FPS", confirmed=False)
        paired = self.new_engine().trial_finish(str(self.config), "50 FPS, MainThread 20 ms, GPU 16 ms", confirmed=True)
        self.assertEqual(paired["baseline"], baseline["id"])
        result = self.engine.flight_compare(paired["baseline"], paired["after"])
        self.assertEqual(result["assessment"]["status"], "better")
        self.assertEqual(result["metrics"][0]["percent"], "+25.0%")
        self.assertFalse(self.new_engine().trial_status(str(self.config))["active"])
        self.assertTrue(self.new_engine().trial_status(str(self.config))["completed"])
        report = self.engine.flight_report(paired["baseline"], paired["after"])
        self.assertIn("Heathrow baseline", report)
        self.assertIn("+25.0%", report)
        self.assertNotIn(str(self.root), report)

    def test_baseline_must_match_current_settings_and_have_conditions(self):
        empty = self.baseline(aircraft="")
        with self.assertRaisesRegex(ValueError, "aircraft"):
            self.engine.trial_start(str(self.config), empty["id"])
        baseline = self.baseline()
        self.apply_cpu_change()
        with self.assertRaisesRegex(ValueError, "current graphics differ"):
            self.engine.trial_start(str(self.config), baseline["id"])

    def test_active_baseline_is_protected_and_ending_keeps_settings_and_samples(self):
        baseline = self.baseline()
        self.engine.trial_start(str(self.config), baseline["id"])
        with self.assertRaisesRegex(ValueError, "End the active"):
            self.engine.flight_delete(baseline["id"])
        self.apply_cpu_change()
        current = self.config.read_bytes()
        self.engine.trial_end(str(self.config))
        self.assertEqual(self.config.read_bytes(), current)
        self.assertEqual(FlightTests().load(baseline["id"])["name"], baseline["name"])
        self.assertFalse(self.engine.trial_status(str(self.config))["active"])

    def test_finishing_can_retry_after_metadata_write_failure_without_duplicate_sample(self):
        baseline = self.baseline()
        self.engine.trial_start(str(self.config), baseline["id"])
        self.apply_cpu_change()
        with patch("trimline_trials.write_json", side_effect=PermissionError("metadata unavailable")):
            with self.assertRaises(PermissionError):
                self.engine.trial_finish(str(self.config), "50 FPS", confirmed=True)
        self.assertEqual(len(FlightTests().list()), 2)
        self.engine.trial_finish(str(self.config), "50 FPS", confirmed=True)
        self.assertEqual(len(FlightTests().list()), 2)

    def test_comparison_calls_out_missing_conditions_and_mixed_results(self):
        first = self.baseline()
        second = self.baseline(name="After", aircraft="B737", readout="50 FPS, MainThread 20 ms, GPU 16 ms")
        result = self.engine.flight_compare(first["id"], second["id"])
        self.assertEqual(result["assessment"]["status"], "caution")
        self.assertTrue(result["assessment"]["warnings"])
        second = self.baseline(name="Mixed", readout="50 FPS, MainThread 20 ms, GPU 25 ms")
        self.assertEqual(self.engine.flight_compare(first["id"], second["id"])["assessment"]["status"], "mixed")

    def test_missing_active_baseline_remains_endable(self):
        baseline = self.baseline()
        self.engine.trial_start(str(self.config), baseline["id"])
        FlightTests().path(baseline["id"]).unlink()
        status = self.engine.trial_status(str(self.config))
        self.assertTrue(status["active"])
        self.assertFalse(status["can_finish"])
        self.engine.trial_end(str(self.config))
        self.assertFalse(self.engine.trial_status(str(self.config))["active"])


if __name__ == "__main__":
    unittest.main()
