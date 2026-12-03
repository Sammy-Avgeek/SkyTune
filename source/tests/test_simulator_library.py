import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, sim


class SimulatorLibraryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.root / "Roaming"),
                                                "LOCALAPPDATA": str(self.root / "Local")}))
        self.detected = self.root / "Detected/UserCfg.opt"
        self.manual = self.root / "Other/UserCfg.opt"
        self.detected.parent.mkdir()
        self.manual.parent.mkdir()
        for file in (self.detected, self.manual):
            shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2024.opt"), file)
        self.original = self.detected.read_bytes()
        self.enterContext(patch.object(sim, "detect_usercfgs", return_value=[("MSFS 2024 · Steam", str(self.detected))]))
        self.engine = TrimlineEngine()

    def item(self, path):
        return next(row for row in self.engine.simulator_library()["items"] if row["path"] == str(path))

    def test_multiple_manual_locations_and_names_survive_restart(self):
        self.engine.library_add(str(self.manual))
        item = self.item(self.manual)
        self.engine.library_update(item["id"], "My test setup", True)
        self.engine.save_preferences({"remember_simulator": False})
        fresh = TrimlineEngine()
        result = fresh.scan()
        self.assertEqual(result["installs"][0]["label"], "My test setup")
        self.assertEqual(len(result["installs"]), 2)
        self.assertEqual(self.detected.read_bytes(), self.original)
        self.assertEqual(self.manual.read_bytes(), self.original)
        self.assertTrue(all(row["summary"] for row in result["library"]["items"]))
        self.assertIn("Unlimited", [value["value"] for value in result["library"]["items"][0]["summary"]])
        self.assertIn("75", [value["value"] for value in result["library"]["items"][0]["summary"]])

    def test_unavailable_location_remains_visible_and_can_be_forgotten(self):
        self.engine.library_add(str(self.manual))
        self.engine.save_preferences({"selected_path": str(self.manual)})
        item = self.item(self.manual)
        self.manual.unlink()
        self.assertFalse(self.item(self.manual)["available"])
        self.engine.library_remove(item["id"])
        self.assertEqual(len(self.engine.simulator_library()["items"]), 1)
        self.assertEqual(self.engine.preferences()["selected_path"], "")
        self.assertEqual(self.detected.read_bytes(), self.original)

    def test_forgetting_detected_metadata_keeps_detection_and_files(self):
        item = self.item(self.detected)
        self.engine.library_update(item["id"], "Pinned sim", True)
        self.engine.library_remove(item["id"])
        restored = self.item(self.detected)
        self.assertFalse(restored["favourite"])
        self.assertEqual(restored["label"], "MSFS 2024 · Steam")
        self.assertEqual(self.detected.read_bytes(), self.original)
        with self.assertRaises(ValueError):
            self.engine.library_update("unknown", "Name", True)

    def test_preparation_is_per_simulator_and_survives_restart(self):
        plan = {"aircraft": "A320neo", "conditions": "EGLL 27L · overcast", "note": "Repeat cockpit view",
                "checks": ["aircraft", "conditions"]}
        self.engine.preflight_save(str(self.detected), plan)
        fresh = TrimlineEngine()
        result = fresh.preflight(str(self.detected))
        self.assertEqual(result["plan"], plan)
        self.assertTrue(result["settings"])
        self.assertTrue(result["checks"])
        self.assertEqual(fresh.preflight(str(self.manual))["plan"]["aircraft"], "")
        with self.assertRaises(ValueError):
            fresh.preflight_save(str(self.detected), {**plan, "checks": ["unknown"]})
        self.assertEqual(self.detected.read_bytes(), self.original)
