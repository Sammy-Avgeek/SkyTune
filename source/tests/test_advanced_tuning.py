import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, sim
from trimline_advanced import plan
import trimline_ai_settings as ai


class AdvancedTuningTests(unittest.TestCase):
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

    def test_explicit_graphics_with_restart_safe_undo_and_display_preserved(self):
        review = self.engine.advanced_preview(str(self.cfg), {"Graphics/Terrain/LoDFactor": 125,
            "Graphics/VolumetricClouds/Quality": "2", "Graphics/Texture/Quality": "keep"})
        self.assertEqual(len(review["changes"]), 2)
        self.assertEqual(self.cfg.read_bytes(), self.original)
        self.engine.apply(review["token"])
        current = sim.UserCfg.load(self.cfg)
        self.assertEqual(current.get("Graphics/Terrain/LoDFactor"), "1.250000")
        self.assertEqual(current.get("Graphics/VolumetricClouds/Quality"), "2")
        changed = sim.diff_known_settings(sim.UserCfg(self.original.decode()), current)
        self.assertEqual({row["path"] for row in changed}, {"Graphics/Terrain/LoDFactor", "Graphics/VolumetricClouds/Quality"})
        TrimlineEngine().undo(str(self.cfg))
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_selection_keeps_required_custom_preset(self):
        self.cfg.write_bytes(self.original.replace(b"Preset Custom", b"Preset High"))
        review = self.engine.advanced_preview(str(self.cfg), {"Graphics/Terrain/LoDFactor": 150, "Graphics/VolumetricClouds/Quality": "3"})
        terrain = next(row for row in review["changes"] if row["label"] == "Terrain detail distance")
        self.engine.select_settings(review["token"], [terrain["id"]])
        self.engine.apply(review["token"])
        current = sim.UserCfg.load(self.cfg)
        self.assertEqual(current.get("Graphics/Preset"), "Custom")
        self.assertEqual(current.get("Graphics/VolumetricClouds/Quality"), "1")

    def test_extended_values_require_explicit_mode(self):
        with self.assertRaises(ValueError): self.engine.advanced_preview(str(self.cfg), {"Graphics/Terrain/LoDFactor": 600})
        self.engine.advanced_preview(str(self.cfg), {"Graphics/Terrain/LoDFactor": 600}, extended=True)
        with self.assertRaises(ValueError): self.engine.advanced_controls(str(self.cfg), extended="yes")
        regular = {row["path"] for row in self.engine.advanced_controls(str(self.cfg))["controls"]}
        extended = {row["path"] for row in self.engine.advanced_controls(str(self.cfg), True)["controls"]}
        self.assertNotIn("Graphics/Terrain/POMMaxDist", regular)
        self.assertIn("Graphics/Terrain/POMMaxDist", extended)

    def test_unknown_nonfinite_out_of_step_and_display_values_rejected(self):
        for values in ({"Video/FrameLimiter": 40}, {"Graphics/Unknown": "keep"}, {"Graphics/Texture/Quality": 1},
                       {"Graphics/Terrain/LoDFactor": float("nan")}, {"Graphics/Terrain/LoDFactor": True},
                       {"Graphics/Terrain/LoDFactor": 103}, {"Graphics/VolumetricClouds/Quality": "9"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                plan(sim.UserCfg.load(self.cfg), values)
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_edition_fields_and_running_or_changed_file_protection(self):
        controls = self.engine.advanced_controls(str(self.cfg))["controls"]
        self.assertTrue(all(row["path"].startswith("Graphics/") for row in controls))
        review = self.engine.advanced_preview(str(self.cfg), {"Graphics/Terrain/LoDFactor": 150})
        with patch.object(sim, "sim_running", return_value=True), self.assertRaises(ValueError): self.engine.apply(review["token"])
        self.cfg.write_bytes(self.original + b"\n")
        with self.assertRaises(ValueError): self.engine.apply(review["token"])
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2020.opt"), self.cfg)
        self.assertNotIn("Graphics/Procedural/TreesQuality", {row["path"] for row in self.engine.advanced_controls(str(self.cfg))["controls"]})

    def test_ai_key_encrypted_never_returned_and_blank_keeps_key(self):
        with patch.object(sim, "dpapi_available", return_value=True), patch.object(sim, "_dpapi", side_effect=lambda data, protect: data[::-1]):
            result = ai.save("openai", model="my-model", key="sample-test-key")
            self.assertTrue(result["has_key"])
            self.assertEqual(result["storage"], "dpapi")
            self.assertNotIn("sample-test-key", repr(result))
            self.assertNotIn(b"sample-test-key", (Path(sim.config_dir()) / sim.KEY_DPAPI).read_bytes())
            self.assertFalse((Path(sim.config_dir()) / sim.KEY_PLAIN).exists())
            ai.save("anthropic", key="")
            self.assertEqual(sim.load_api_key()[0], "sample-test-key")
            self.assertFalse(ai.remove_key()["has_key"])

    def test_vr_graphics_apply_and_selection_preserve_pc_and_undo_exactly(self):
        original = self.original.replace(b"Preset Custom", b"Preset High")
        self.cfg.write_bytes(original)
        review = self.engine.advanced_preview(str(self.cfg), {"GraphicsVR/Terrain/LoDFactor": 100,
            "GraphicsVR/VolumetricClouds/Quality": "2"}, scope="vr")
        self.assertEqual(review["advanced_scope"], "vr")
        self.assertTrue(any(row["label"] == "VR graphics preset" and row["required"] for row in review["changes"]))
        terrain = next(row for row in review["changes"] if "Terrain LOD" in row["label"])
        self.engine.select_settings(review["token"], [terrain["id"]])
        self.engine.apply(review["token"])
        current = sim.UserCfg.load(self.cfg)
        self.assertEqual(current.get("GraphicsVR/Terrain/LoDFactor"), "1.000000")
        self.assertEqual(current.get("GraphicsVR/Preset"), "Custom")
        self.assertEqual(current.get("GraphicsVR/VolumetricClouds/Quality"), "1")
        self.assertEqual(current.get("Graphics/Preset"), "High")
        changed = sim.diff_known_settings(sim.UserCfg(original.decode()), current)
        self.assertTrue(all(row["path"].startswith("GraphicsVR/") for row in changed))
        TrimlineEngine().undo(str(self.cfg))
        self.assertEqual(self.cfg.read_bytes(), original)

    def test_effect_switches_are_existing_only_and_quality_does_not_enable(self):
        controls = {row["path"]: row for row in self.engine.advanced_controls(str(self.cfg))["controls"]}
        self.assertIn("Graphics/MotionBlur/Enabled", controls)
        self.assertIn("Graphics/Particles/Quality", controls)
        self.assertNotIn("Graphics/PostProcess/FilmGrain", controls)
        self.assertIn("currently switched off", controls["Graphics/DOF/Quality"]["help"])
        review = self.engine.advanced_preview(str(self.cfg), {"Graphics/MotionBlur/Enabled": "1", "Graphics/VolumetricClouds/Enabled": "0",
                                                            "Graphics/DOF/Quality": "2"})
        self.engine.apply(review["token"])
        current = sim.UserCfg.load(self.cfg)
        self.assertEqual(current.get("Graphics/MotionBlur/Enabled"), "1")
        self.assertEqual(current.get("Graphics/VolumetricClouds/Enabled"), "0")
        self.assertEqual(current.get("Graphics/DOF/Quality"), "2")
        self.assertEqual(current.get("Graphics/DOF/Enabled"), "0")

    def test_existing_legacy_effects_can_be_explicitly_switched_without_other_changes(self):
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_legacy.opt"), self.cfg)
        original = self.cfg.read_bytes()
        review = self.engine.advanced_preview(str(self.cfg), {"Graphics/PostProcess/FilmGrain": "0", "Graphics/PostProcess/Fringe": "0"})
        self.engine.apply(review["token"])
        current = sim.UserCfg.load(self.cfg)
        changed = {row["path"] for row in sim.diff_known_settings(sim.UserCfg(original.decode()), current)}
        self.assertTrue(changed <= {"Graphics/PostProcess/FilmGrain", "Graphics/PostProcess/Fringe", "Graphics/Preset"})
        self.assertEqual(current.get("Graphics/PostProcess/FilmGrain"), "0")
        self.engine.undo(str(self.cfg))
        self.assertEqual(self.cfg.read_bytes(), original)

    def test_invalid_vr_scope_missing_fields_and_cross_scope_writes_are_rejected(self):
        with self.assertRaises(ValueError): self.engine.advanced_controls(str(self.cfg), scope="both")
        with self.assertRaises(ValueError): self.engine.advanced_preview(str(self.cfg), {"Graphics/Terrain/LoDFactor": 100}, scope="vr")
        with self.assertRaises(ValueError): self.engine.advanced_preview(str(self.cfg), {"GraphicsVR/MotionBlur/Enabled": "1"}, scope="vr")
        with self.assertRaises(ValueError): self.engine.advanced_preview(str(self.cfg), {"Graphics/MotionBlur/Enabled": "2"})
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2020.opt"), self.cfg)
        self.assertEqual(self.engine.advanced_controls(str(self.cfg), scope="vr")["controls"], [])

    def test_saved_monitor_profile_does_not_overwrite_vr_graphics(self):
        self.engine.profile_save(str(self.cfg), "Monitor setup")
        current = sim.UserCfg.load(self.cfg)
        current.set("GraphicsVR/Terrain/LoDFactor", "1.500000")
        current.set("Graphics/Terrain/LoDFactor", "1.250000")
        current.save(self.cfg)
        profiles = self.engine.profiles()["profiles"]
        self.engine.profile_preview(str(self.cfg), profiles[0]["id"])
        self.assertTrue(self.engine.settings_review.changes)
        self.assertFalse(any(row["path"].startswith("GraphicsVR/") for row in self.engine.settings_review.changes))

    def test_alternate_traffic_fields_follow_the_existing_schema(self):
        self.cfg.write_bytes(self.original.replace(b"AircraftTrafficQuantity 1", b"AirQuality 2"))
        controls = {row["path"] for row in self.engine.advanced_controls(str(self.cfg))["controls"]}
        self.assertIn("Graphics/Traffic/AirQuality", controls)
        self.assertNotIn("Graphics/Traffic/AircraftTrafficQuantity", controls)
        review = self.engine.advanced_preview(str(self.cfg), {"Graphics/Traffic/AirQuality": "0"})
        self.engine.apply(review["token"])
        self.assertEqual(sim.UserCfg.load(self.cfg).get("Graphics/Traffic/AirQuality"), "0")

    def test_invalid_ai_settings_or_encryption_failure_preserve_existing_key(self):
        sim.save_api_key("old-test-key", allow_dpapi=False)
        for kwargs in ({"provider": "bad"}, {"provider": "openai", "base_url": "http://remote.test"},
                       {"provider": "openai", "key": "has spaces"}, {"provider": "openai", "model": "x"*101}):
            with self.assertRaises(ValueError): ai.save(**kwargs)
        with patch.object(sim, "dpapi_available", return_value=False), self.assertRaises(ValueError):
            ai.save("openai", key="new-test-key")
        self.assertEqual(sim.load_api_key()[0], "old-test-key")
        with patch.object(sim, "dpapi_available", return_value=True), patch.object(sim, "_dpapi", side_effect=OSError("unavailable")), self.assertRaises(OSError):
            ai.save("openai", key="new-test-key")
        self.assertEqual(sim.load_api_key()[0], "old-test-key")

    def test_desktop_no_longer_launches_or_packages_legacy_tools(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("desktop/main.cjs", "desktop/preload.cjs", "desktop/renderer.js", "desktop/forge.config.cjs", "build_desktop.ps1", "package_desktop.py"):
            text = (root / name).read_text(encoding="utf-8")
            self.assertNotIn("SkyTuneTools.exe", text)
            self.assertNotIn("api.tools(", text)


if __name__ == "__main__": unittest.main()
