import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, fingerprint, sim
from trimline_drafts import SettingsDrafts


class SettingsDraftTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.root / "Roaming"), "LOCALAPPDATA": str(self.root / "Local")}))
        self.enterContext(patch.object(sim, "sim_running", return_value=False))
        self.cfg = self.root / "UserCfg.opt"
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2024.opt"), self.cfg)
        self.original = self.cfg.read_bytes()
        self.engine = TrimlineEngine()
        self.engine.hardware = sim.DEMO_HW.copy()

    def revision(self):
        return self.engine.advanced_controls(str(self.cfg))["revision"]

    def save(self, values, kind="advanced", scope="pc", revision=None):
        return self.engine.draft_save(str(self.cfg), kind, scope, values, revision or self.revision())

    def test_restart_recovers_draft_without_changing_simulator(self):
        self.save({"Graphics/Terrain/LoDFactor": 150})
        row = TrimlineEngine().drafts(str(self.cfg))["items"][0]
        self.assertEqual(row["values"], {"Graphics/Terrain/LoDFactor": 150})
        self.assertFalse(row["stale"])
        self.assertEqual(self.cfg.read_bytes(), self.original)
        self.assertTrue(SettingsDrafts(str(self.cfg)).file("advanced", "pc").is_file())

    def test_pc_vr_display_and_other_simulator_are_isolated(self):
        self.save({"Graphics/Terrain/LoDFactor": 150})
        self.save({"GraphicsVR/Terrain/LoDFactor": 100}, scope="vr")
        self.save({"Video/AntiAliasing": "TAA"}, kind="display")
        second = self.root / "another.opt"
        second.write_bytes(self.original)
        self.assertEqual(self.engine.drafts(str(second))["items"], [])
        rows = self.engine.drafts(str(self.cfg))["items"]
        self.assertEqual({(r["kind"], r["scope"]) for r in rows}, {("advanced", "pc"), ("advanced", "vr"), ("display", "pc")})
        self.engine.draft_clear(str(self.cfg), "advanced", "pc")
        self.assertEqual(len(self.engine.drafts(str(self.cfg))["items"]), 2)
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_source_change_requires_explicit_rebase_and_second_change_is_rejected(self):
        revision = self.revision()
        self.save({"Graphics/Terrain/LoDFactor": 150})
        self.cfg.write_bytes(self.original + b"\n")
        data = self.engine.drafts(str(self.cfg))
        self.assertTrue(data["items"][0]["stale"])
        with self.assertRaisesRegex(ValueError, "changed on disk"):
            self.save({"Graphics/Terrain/LoDFactor": 200}, revision=revision)
        with self.assertRaisesRegex(ValueError, "changed on disk"):
            self.engine.draft_resume(str(self.cfg), "advanced", "pc", revision)
        latest = self.engine.draft_resume(str(self.cfg), "advanced", "pc", data["revision"])
        self.assertFalse(latest["items"][0]["stale"])
        self.assertEqual(self.cfg.read_bytes(), self.original + b"\n")

    def test_unavailable_wrong_scope_and_invalid_values_are_rejected(self):
        for values, kind, scope in [({"GraphicsVR/Terrain/LoDFactor": 100}, "advanced", "pc"),
                                   ({"Video/AntiAliasing": "2"}, "advanced", "pc"),
                                   ({"Graphics/Texture/Quality": "99"}, "advanced", "pc"),
                                   ({"Graphics/Terrain/LoDFactor": True}, "advanced", "pc"),
                                   ({"Graphics/Terrain/LoDFactor": float("nan")}, "advanced", "pc"),
                                   ({"../elsewhere": 1}, "advanced", "pc")]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.save(values, kind, scope)
        self.assertEqual(self.engine.drafts(str(self.cfg))["items"], [])

    def test_blank_numeric_choice_can_be_recovered_for_correction_but_not_applied(self):
        self.save({"Graphics/Terrain/LoDFactor": ""})
        data = self.engine.drafts(str(self.cfg))
        self.assertEqual(data["items"][0]["values"]["Graphics/Terrain/LoDFactor"], "")
        with self.assertRaises(ValueError):
            self.engine.advanced_preview(str(self.cfg), data["items"][0]["values"])
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_partial_apply_keeps_unselected_saved_choices(self):
        values = {"Graphics/Terrain/LoDFactor": 150, "Graphics/VolumetricClouds/Quality": "3"}
        self.save(values)
        review = self.engine.advanced_preview(str(self.cfg), values)
        selected = next(row["id"] for row in review["changes"] if row["label"] == "Terrain detail distance")
        self.engine.select_settings(review["token"], [selected])
        result = self.engine.apply(review["token"])
        self.assertIn("Graphics/Terrain/LoDFactor", result["applied_paths"])
        row = self.engine.drafts(str(self.cfg))["items"][0]
        self.assertEqual(row["values"], {"Graphics/VolumetricClouds/Quality": "3"})
        self.assertFalse(row["stale"])

    def test_complete_apply_removes_saved_choices_and_undo_still_works(self):
        values = {"Graphics/Terrain/LoDFactor": 150}
        self.save(values)
        review = self.engine.advanced_preview(str(self.cfg), values)
        self.engine.apply(review["token"])
        self.assertEqual(self.engine.drafts(str(self.cfg))["items"], [])
        self.engine.undo(str(self.cfg))
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_corrupt_record_is_ignored_without_deleting_it(self):
        self.save({"Graphics/Terrain/LoDFactor": 150})
        file = SettingsDrafts(str(self.cfg)).file("advanced", "pc")
        file.write_text('{"values": "broken"}')
        self.assertEqual(self.engine.drafts(str(self.cfg))["items"], [])
        self.assertEqual(file.read_text(), '{"values": "broken"}')


if __name__ == "__main__":
    unittest.main()

