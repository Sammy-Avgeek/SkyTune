import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, sim
from trimline_display import describe, plan


class NativeDisplayTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.root / "Roaming"), "LOCALAPPDATA": str(self.root / "Local")}))
        self.enterContext(patch.object(sim, "sim_running", return_value=False))
        self.enterContext(patch("trimline_engine.hags_enabled", return_value=True))
        self.cfg = self.root / "UserCfg.opt"
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2024.opt"), self.cfg)
        self.original = self.cfg.read_bytes()
        self.engine = TrimlineEngine()
        self.engine.hardware = {**sim.DEMO_HW, "gpu": "NVIDIA GeForce RTX 3070 Ti"}

    def test_native_choices_apply_only_explicit_settings_and_restart_safe_undo(self):
        result = self.engine.display_preview(str(self.cfg), {"Video/DLSSMode": "BALANCED", "Video/FrameGeneration": "FSRFG", "Video/FrameLimiter": 40})
        self.assertTrue(result["manual"])
        self.assertTrue(all(row["required"] for row in result["changes"]))
        self.assertEqual(self.cfg.read_bytes(), self.original)
        self.engine.apply(result["token"])
        current = sim.UserCfg.load(self.cfg)
        changed = {row["path"] for row in sim.diff_known_settings(sim.UserCfg(self.original.decode()), current)}
        self.assertEqual(changed, {"Video/DLSSMode", "Video/FrameGeneration", "Video/FrameLimiter"})
        self.assertEqual(current.get("Video/FullScreenResolution"), "2560 1440")
        self.assertEqual(current.get("Video/AntiAliasingVR"), "TAA")
        self.assertTrue(TrimlineEngine().dashboard(str(self.cfg))["can_undo"])
        TrimlineEngine().undo(str(self.cfg))
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_taa_resolution_and_sharpening_are_explicit_percentages(self):
        result = self.engine.display_preview(str(self.cfg), {"Video/AntiAliasing": "TAA", "Video/PrimaryScaling": 85, "Video/SharpenAmount": 120})
        self.engine.apply(result["token"])
        current = sim.UserCfg.load(self.cfg)
        self.assertEqual(current.get("Video/PrimaryScaling"), "0.850000")
        self.assertEqual(current.get("Video/SharpenAmount"), "1.200000")
        self.assertEqual(current.get("Graphics/VolumetricClouds/Quality"), sim.UserCfg(self.original.decode()).get("Graphics/VolumetricClouds/Quality"))

    def test_upscaler_dependent_controls_do_not_write_inactive_settings(self):
        for values in ({"Video/PrimaryScaling": 85}, {"Video/FSRMode": "PERFORMANCE"}, {"Video/NBFramesToGenerate": "1"}):
            with self.assertRaises(ValueError): self.engine.display_preview(str(self.cfg), values)
        result = self.engine.display_preview(str(self.cfg), {"Video/AntiAliasing": "FSR", "Video/FSRMode": "QUALITY"})
        self.assertEqual(len(result["changes"]), 2)
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_invalid_unknown_and_nonfinite_values_are_rejected(self):
        for values in ({"Video/FrameLimiter": True}, {"Video/FrameLimiter": 241}, {"Video/FrameLimiter": 40.5},
                       {"Video/PrimaryScaling": float("nan")}, {"Video/SharpenAmount": "100"},
                       {"Video/DLSSMode": "invented"}, {"Video/FullScreenResolution": "800 600"}):
            with self.assertRaises(ValueError): self.engine.display_preview(str(self.cfg), values)
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_gpu_and_gpu_scheduling_gate_nvidia_modes(self):
        self.engine.hardware["gpu"] = "AMD Radeon RX 7800 XT"
        for values in ({"Video/AntiAliasing": "DLSS"}, {"Video/DLSSMode": "BALANCED"}, {"Video/FrameGeneration": "DLSSG"}):
            with self.assertRaises(ValueError): self.engine.display_preview(str(self.cfg), values)
        self.engine.hardware["gpu"] = "NVIDIA GeForce RTX 4080"
        with patch("trimline_engine.hags_enabled", return_value=False), self.assertRaises(ValueError):
            self.engine.display_preview(str(self.cfg), {"Video/FrameGeneration": "DLSSG"})
        with self.assertRaises(ValueError): self.engine.display_preview(str(self.cfg), {"Video/FrameGeneration": "DLSSG", "Video/NBFramesToGenerate": "3"})

    def test_switching_from_multi_frame_generation_adds_required_2x_dependency(self):
        cfg = sim.UserCfg.load(self.cfg)
        cfg.set("Video/FrameGeneration", "DLSSG")
        cfg.set("Video/NBFramesToGenerate", "3")
        cfg.save(self.cfg)
        self.engine.hardware["gpu"] = "NVIDIA GeForce RTX 5090"
        result = self.engine.display_preview(str(self.cfg), {"Video/FrameGeneration": "FSRFG"})
        self.assertEqual(len(result["changes"]), 2)
        with self.assertRaises(ValueError): self.engine.select_settings(result["token"], [result["changes"][0]["id"]])
        self.engine.apply(result["token"])
        self.assertEqual(sim.UserCfg.load(self.cfg).get("Video/NBFramesToGenerate"), "1")

    def test_legacy_msfs2020_switch_is_reviewed_and_backed_up(self):
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2020.opt"), self.cfg)
        self.engine.hardware["gpu"] = "NVIDIA GeForce RTX 4080"
        result = self.engine.display_preview(str(self.cfg), {"Video/DLSSG": "1"})
        self.assertEqual(len(result["changes"]), 1)
        self.engine.apply(result["token"])
        current = sim.UserCfg.load(self.cfg)
        self.assertEqual(current.get("Video/DLSSG"), "1")
        self.assertNotIn("Video/FrameGeneration", current.index)
        self.assertNotIn("Video/FSRMode", current.index)

    def test_running_simulator_and_changed_file_block_manual_apply(self):
        result = self.engine.display_preview(str(self.cfg), {"Video/FrameLimiter": 40})
        with patch.object(sim, "sim_running", return_value=True), self.assertRaises(ValueError): self.engine.apply(result["token"])
        self.cfg.write_bytes(self.original + b"\n")
        with self.assertRaises(ValueError): self.engine.apply(result["token"])

    def test_keep_all_and_unknown_values_are_preserved(self):
        result = self.engine.display_preview(str(self.cfg), {"Video/DLSSMode": "keep"})
        self.assertEqual(result["changes"], [])
        with self.assertRaises(ValueError): self.engine.apply(result["token"])
        self.assertEqual(self.cfg.read_bytes(), self.original)
        cfg = sim.UserCfg.load(self.cfg)
        cfg.set("Video/SharpenAmount", "unknown")
        controls = describe(cfg, self.engine.hardware, True)["controls"]
        self.assertIn("Unrecognised value", [row["current"] for row in controls])

    def test_vr_controls_change_only_the_vr_profile(self):
        result = self.engine.display_preview(str(self.cfg), {"Video/AntiAliasingVR": "DLSS", "Video/DLSSModeVR": "QUALITY",
                                                           "Video/SharpenAmountVR": 120}, scope="vr")
        self.engine.apply(result["token"])
        current = sim.UserCfg.load(self.cfg)
        original = sim.UserCfg(self.original.decode())
        changed = {row["path"] for row in sim.diff_known_settings(original, current)}
        self.assertEqual(changed, {"Video/AntiAliasingVR", "Video/DLSSModeVR", "Video/SharpenAmountVR"})
        self.assertEqual(current.get("Video/AntiAliasing"), original.get("Video/AntiAliasing"))
        self.assertEqual(current.get("Video/DLSSMode"), original.get("Video/DLSSMode"))
        self.engine.undo(str(self.cfg))
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_vr_scope_and_missing_fields_are_safe(self):
        for values in ({"Video/FrameGenerationVR": "DLSSG"}, {"Video/AntiAliasing": "TAA"}):
            with self.assertRaises(ValueError): self.engine.display_preview(str(self.cfg), values, scope="vr")
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2020.opt"), self.cfg)
        before = self.cfg.read_bytes()
        self.assertEqual(self.engine.display_controls(str(self.cfg), scope="vr")["controls"], [])
        with self.assertRaises(ValueError): self.engine.display_preview(str(self.cfg), {"Video/AntiAliasingVR": "TAA"}, scope="vr")
        self.assertEqual(self.cfg.read_bytes(), before)


if __name__ == "__main__": unittest.main()
