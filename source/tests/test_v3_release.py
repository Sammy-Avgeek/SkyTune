import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, sim
from trimline_library import FlightPreparation, CHECKS
from trimline_workspace import write_json


class V3ReleaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.root / "Roaming"), "LOCALAPPDATA": str(self.root / "Local")}))
        self.enterContext(patch.object(sim, "sim_running", return_value=False))
        self.enterContext(patch.object(sim, "detect_usercfgs", return_value=[]))
        self.path = self.root / "UserCfg.opt"
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2024.opt"), self.path)
        self.other = self.root / "Other/UserCfg.opt"
        self.other.parent.mkdir()
        shutil.copyfile(self.path, self.other)
        self.original = self.path.read_bytes()
        self.engine = TrimlineEngine()
        self.plan = {"aircraft": "A320neo", "conditions": "EGLL · overcast", "note": "Repeat the approach", "checks": list(CHECKS)}

    def test_welcome_is_persistent_and_invalid_choices_do_not_finish_it(self):
        self.assertFalse(self.engine.scan()["setup"]["completed"])
        self.assertFalse(self.engine.scan()["setup"]["returning"])
        with self.assertRaises(ValueError):
            self.engine.finish_setup({"goal": "unknown"})
        self.assertFalse(self.engine.workspace.setup_status()["completed"])
        self.engine.finish_setup({"goal": "Smooth & steady", "traffic": "Low", "selected_path": str(self.path)})
        fresh = TrimlineEngine()
        self.assertTrue(fresh.scan()["setup"]["completed"])
        self.assertEqual(fresh.preferences()["traffic"], "Low")
        self.assertEqual(fresh.preferences()["selected_path"], str(self.path))
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_upgrade_is_recognised_and_skip_keeps_preferences(self):
        self.engine.save_preferences({"goal": "Best visuals"})
        self.assertTrue(self.engine.workspace.setup_status()["returning"])
        self.engine.finish_setup()
        self.assertEqual(self.engine.preferences()["goal"], "Best visuals")

    def test_custom_checks_migrate_old_plans_and_remain_per_simulator(self):
        self.engine.preflight_save(str(self.path), self.plan)
        result = self.engine.preflight_task(str(self.path), title="Head tracking centred")
        key = next(key for key in result["tasks"] if key not in CHECKS)
        self.assertEqual(result["plan"], self.plan)
        completed = {**self.plan, "checks": [*self.plan["checks"], key]}
        self.engine.preflight_save(str(self.path), completed)
        fresh = TrimlineEngine()
        self.assertIn(key, fresh.preflight(str(self.path))["plan"]["checks"])
        self.assertNotIn(key, fresh.preflight(str(self.other))["tasks"])
        fresh.preflight_task(str(self.path), task_id=key)
        self.assertEqual(fresh.preflight(str(self.path))["plan"], self.plan)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_custom_checks_validate_duplicates_limits_and_malformed_storage(self):
        for title in ("", "x" * 81, "Bad\ncheck", []):
            with self.assertRaises(ValueError):
                self.engine.preflight_task(str(self.path), title=title)
        with self.assertRaises(ValueError):
            self.engine.preflight_task(str(self.path), title=next(iter(CHECKS.values())).upper())
        for index in range(12):
            self.engine.preflight_task(str(self.path), title=f"Personal check {index}")
        with self.assertRaises(ValueError): self.engine.preflight_task(str(self.path), title="One more")
        with self.assertRaises(ValueError): self.engine.preflight_task(str(self.path), task_id="aircraft")
        plan = FlightPreparation(str(self.path))
        write_json(plan.file.with_name(plan.file.stem + "-tasks.json"), {"invalid": "Bad", "custom_0123456789abcdef": []})
        self.assertEqual(plan.tasks(), CHECKS)
        with self.assertRaises(ValueError): plan.save({**self.plan, "checks": [["aircraft"]]})

    def test_journal_merges_filters_and_exports_persistent_records(self):
        with self.assertRaises(ValueError):
            self.engine.preflight_finish(str(self.path), {**self.plan, "checks": []})
        self.engine.preflight_finish(str(self.path), self.plan)
        self.engine.flight_save(str(self.path), "Baseline", "A320neo", "EGLL · overcast", "Cockpit view", "42 FPS, GPU 20 ms")
        self.engine.workspace.record(str(self.path), "Settings applied", "One change")
        self.engine.workspace.record(str(self.other), "Other simulator", "Should not appear in selected scope")
        fresh = TrimlineEngine()
        rows = fresh.session_history(str(self.path))["items"]
        self.assertEqual({row["kind"] for row in rows}, {"preparation", "flight", "change"})
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(fresh.session_history()["items"]), 4)
        self.assertEqual(len(fresh.session_history(kind="preparation", search="APPROACH", days=7)["items"]), 1)
        report = fresh.session_report(str(self.path), kind="preparation")
        self.assertIn("Repeat the approach", report)
        self.assertIn("Controller inputs checked", report)
        self.assertNotIn(str(self.root), report)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_journal_retains_snapshot_and_ignores_corrupt_records(self):
        self.engine.preflight_finish(str(self.path), self.plan)
        self.engine.preflight_save(str(self.path), {**self.plan, "note": "Changed later"})
        self.assertEqual(self.engine.session_history()["items"][0]["notes"], "Repeat the approach")
        for filters in ({"kind": "unknown"}, {"days": -1}, {"search": "x" * 101}):
            with self.assertRaises(ValueError): self.engine.session_history(**filters)
        file = Path(sim.skytune_data_dir()) / "prepared-flights.json"
        file.write_text('[{"id":42}]', encoding="utf-8")
        self.assertEqual(self.engine.session_history()["items"], [])


if __name__ == "__main__":
    unittest.main()
