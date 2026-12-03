import copy
import ctypes
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, sim
import trimline_nvidia as nv


class DesktopUpdateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.roaming = self.root / "Roaming"
        self.sim = self.roaming / "Microsoft Flight Simulator 2024"
        self.sim.mkdir(parents=True)
        self.packages = self.root / "Packages"
        self.community = self.packages / "Community"
        (self.community / "addon-a").mkdir(parents=True)
        (self.community / "addon-a" / "layout.json").write_text("{}")
        self.old = self.packages / "Community-old"
        self.cfg = self.sim / "UserCfg.opt"
        source = Path(__file__).with_name("sample_UserCfg_2024.opt").read_text()
        self.cfg.write_text(source.replace(r"C:\Users\Sam\AppData\Roaming\Microsoft Flight Simulator 2024\Packages", str(self.packages)))
        self.original = self.cfg.read_bytes()
        self.cache = self.sim / "cache"
        self.cache.mkdir()
        (self.cache / "shader.bin").write_bytes(b"cache" * 100)
        (self.cache / "Community").mkdir()
        (self.cache / "Community" / "keep").write_text("protected")
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.roaming), "LOCALAPPDATA": str(self.root / "Local")}))
        self.enterContext(patch.object(sim, "sim_running", return_value=False))
        self.engine = TrimlineEngine()

    def scan(self):
        return self.engine.update_scan(str(self.cfg))

    def isolate(self):
        plan = self.scan()
        self.assertTrue(plan["can_isolate"])
        self.engine.update_apply(plan["token"], [], True)

    def test_scan_cleanup_and_restore_preserve_addons_and_current_config(self):
        plan = self.scan()
        self.assertEqual(Path(plan["rename_to"]), self.old)
        self.assertEqual(self.cfg.read_bytes(), self.original)
        selected = [item["id"] for item in plan["items"] if item["id"].startswith("simcache_") and item["size"]]
        self.assertTrue(selected)
        result = self.engine.update_apply(plan["token"], selected, True)
        self.assertEqual(result["freed"], 500)
        self.assertFalse((self.cache / "shader.bin").exists())
        self.assertTrue((self.cache / "Community" / "keep").exists())
        self.assertTrue((self.old / "addon-a" / "layout.json").exists())
        self.assertEqual(list(self.community.iterdir()), [])
        self.assertEqual(self.cfg.read_bytes(), self.original)
        # Restoring add-ons must not overwrite graphics edits made after cleanup.
        self.cfg.write_bytes(self.original + b"\n")
        preview = self.engine.community_preview(str(self.cfg))
        self.engine.community_restore(preview["token"])
        self.assertTrue((self.community / "addon-a" / "layout.json").exists())
        self.assertFalse(self.old.exists())
        self.assertEqual(self.cfg.read_bytes(), self.original + b"\n")
        self.assertFalse(self.scan()["isolated"])

    def test_existing_old_folder_is_never_overwritten(self):
        self.old.mkdir()
        (self.old / "keep").write_text("original")
        plan = self.scan()
        self.assertFalse(plan["can_isolate"])
        with self.assertRaises(ValueError):
            self.engine.update_apply(plan["token"], [], True)
        self.assertEqual((self.old / "keep").read_text(), "original")

    def test_new_addons_block_restore_without_losing_either_folder(self):
        self.isolate()
        (self.community / "new-addon").mkdir()
        with self.assertRaisesRegex(ValueError, "new add-ons"):
            self.engine.community_preview(str(self.cfg))
        self.assertTrue((self.community / "new-addon").exists())
        self.assertTrue((self.old / "addon-a").exists())

    def test_settings_change_and_running_sim_block_cleanup(self):
        plan = self.scan()
        self.cfg.write_bytes(self.original + b"\n")
        with self.assertRaisesRegex(ValueError, "changed on disk"):
            self.engine.update_apply(plan["token"], [], True)
        plan = self.scan()
        with patch.object(sim, "sim_running", return_value=True):
            with self.assertRaisesRegex(ValueError, "Close Microsoft Flight Simulator"):
                self.engine.update_apply(plan["token"], [], True)
        self.assertFalse(self.old.exists())

    def test_failed_empty_folder_creation_rolls_back_before_cache_deletion(self):
        plan = self.scan()
        mkdir = os.mkdir
        def fail(path, *args, **kwargs):
            if os.path.abspath(path) == str(self.community):
                raise PermissionError("locked")
            return mkdir(path, *args, **kwargs)
        with patch.object(os, "mkdir", side_effect=fail):
            with self.assertRaises(PermissionError):
                self.engine.update_apply(plan["token"], [], True)
        self.assertTrue((self.community / "addon-a" / "layout.json").exists())
        self.assertFalse(self.old.exists())
        self.assertTrue((self.cache / "shader.bin").exists())

    def test_restore_rechecks_new_contents_after_preview(self):
        self.isolate()
        preview = self.engine.community_preview(str(self.cfg))
        (self.community / "new-addon").mkdir()
        with self.assertRaisesRegex(ValueError, "changed since"):
            self.engine.community_restore(preview["token"])
        self.assertTrue((self.old / "addon-a").exists())

    def test_replaced_community_and_forged_cache_selection_are_refused(self):
        plan = self.scan()
        with self.assertRaises(ValueError):
            self.engine.update_apply(plan["token"], ["arbitrary-folder"], False)
        os.rename(self.community, self.packages / "Community-manual")
        self.community.mkdir()
        with self.assertRaisesRegex(ValueError, "Community folder changed"):
            self.engine.update_apply(plan["token"], [], True)
        self.assertTrue((self.packages / "Community-manual" / "addon-a").exists())


class NvidiaTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = temporary.name
        self.current = {"profile": "Microsoft Flight Simulator 2024", "exe": "FlightSimulator2024.exe",
                        "applications": 2, "driver": "600.00", "settings": {
                            "power": {"value": 5, "location": 1, "predefined": 0},
                            "vsync": {"value": 0x60925292, "location": 0, "predefined": 1},
                            "fps": {"value": 0, "location": 0, "predefined": 1}}}
        owner = self
        for key, (_identifier, _title, values) in nv.SETTINGS.items():
            self.current["settings"].setdefault(key, {"value": next(iter(values.values()))[0], "location": 0, "predefined": 1})
        self.saves = 0
        class FakeDriver:
            gpu = "NVIDIA test GPU"
            def __init__(self, edition): self.staged = copy.deepcopy(owner.current)
            def __enter__(self): return self
            def __exit__(self, *_): return False
            def snapshot(self): return copy.deepcopy(self.staged)
            def stage(self, key, target):
                self.staged["settings"][key] = copy.deepcopy(owner.initial["settings"][key] if target.get("inherit") or target.get("location", 0) else target)
            def save(self):
                assert list(Path(owner.directory).glob("nvidia-*.json")), "Recovery must precede SaveSettings"
                owner.saves += 1
                owner.current = copy.deepcopy(self.staged)
        self.initial = copy.deepcopy(self.current)
        self.controls = nv.NvidiaControls(FakeDriver)

    def test_public_windows_abi_sizes(self):
        self.assertEqual(ctypes.sizeof(nv.Setting), 12320)
        self.assertEqual(ctypes.sizeof(nv.Application), 12296)
        self.assertEqual(ctypes.sizeof(nv.Profile), 4116)

    def test_review_commit_recovery_and_restore_inherited_setting(self):
        review = self.controls.preview("2024", self.directory, {"power": "maximum", "fps": "60", "vsync": "keep"})
        self.assertEqual(self.current, self.initial)
        self.assertEqual(self.saves, 0)
        self.assertEqual(len(review["changes"]), 2)
        self.controls.apply(review["token"])
        self.assertEqual(self.saves, 1)
        self.assertEqual(self.current["settings"]["power"]["value"], 1)
        self.assertTrue(self.controls.scan("2024", self.directory)["can_restore"])
        restore = self.controls.preview("2024", self.directory, {}, restore=True)
        self.controls.apply(restore["token"])
        self.assertEqual(self.current, self.initial)

    def test_driver_changes_invalidate_pending_review(self):
        review = self.controls.preview("2024", self.directory, {"fps": "60"})
        self.current["settings"]["fps"]["value"] = 30
        with self.assertRaisesRegex(ValueError, "changed since"):
            self.controls.apply(review["token"])
        self.assertEqual(self.saves, 0)

    def test_unavailable_and_invalid_controls_cannot_write(self):
        self.current["settings"]["fps"] = None
        for values in ({"fps": "60"}, {"global": "maximum"}, {"power": "unsafe"}):
            with self.assertRaises(ValueError):
                self.controls.preview("2024", self.directory, values)
        self.assertEqual(self.saves, 0)

    def test_backup_failure_prevents_driver_commit(self):
        review = self.controls.preview("2024", self.directory, {"fps": "60"})
        with patch.object(Path, "open", side_effect=PermissionError("recovery unavailable")):
            with self.assertRaises(PermissionError): self.controls.apply(review["token"])
        self.assertEqual(self.saves, 0)
        self.assertEqual(self.current, self.initial)

    def test_noop_and_wrong_tokens_cannot_write(self):
        review = self.controls.preview("2024", self.directory, {"power": "keep", "fps": "off"})
        self.assertFalse(review["changes"])
        with self.assertRaises(ValueError): self.controls.apply(review["token"])
        with self.assertRaises(ValueError): self.controls.apply("forged")
        self.assertEqual(self.saves, 0)

    def test_expanded_controls_and_custom_limit_can_be_restored(self):
        values = {"fps": "57", "texture_quality": "performance", "trilinear": "on",
                  "negative_lod": "clamp", "refresh_rate": "highest", "background_fps": "30"}
        review = self.controls.preview("2024", self.directory, values)
        self.assertEqual(len(review["changes"]), 6)
        self.controls.apply(review["token"])
        self.assertEqual(self.current["settings"]["fps"]["value"], 57)
        restore = self.controls.preview("2024", self.directory, {}, restore=True)
        self.controls.apply(restore["token"])
        self.assertEqual(self.current, self.initial)
        for value in ("0", "1001", "-1", "12.5"):
            with self.assertRaises(ValueError):
                self.controls.preview("2024", self.directory, {"fps": value})

    def test_prior_release_history_remains_restorable_with_new_controls(self):
        old_keys = {"power", "vsync", "fps"}
        before = copy.deepcopy(self.current)
        after = copy.deepcopy(self.current)
        after["settings"]["fps"] = {"value": 60, "location": 0, "predefined": 0}
        self.current = copy.deepcopy(after)
        for snapshot in (before, after):
            snapshot["settings"] = {key: value for key, value in snapshot["settings"].items() if key in old_keys}
        Path(self.directory, "nvidia-old.json").write_text(json.dumps({"before": before, "after": after, "changes": ["fps"]}))
        self.assertTrue(self.controls.scan("2024", self.directory)["can_restore"])


if __name__ == "__main__":
    unittest.main()
