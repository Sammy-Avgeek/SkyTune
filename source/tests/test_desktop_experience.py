import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, fingerprint, sim
from trimline_ai import advise_cleanup, OTHER


class DesktopExperienceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.roaming = self.root / "Roaming"
        self.folder = self.roaming / "Microsoft Flight Simulator 2024"
        self.folder.mkdir(parents=True)
        self.config = self.folder / "UserCfg.opt"
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2024.opt"), self.config)
        self.original = self.config.read_bytes()
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.roaming), "LOCALAPPDATA": str(self.root / "Local")}))
        self.enterContext(patch.object(sim, "sim_running", return_value=False))
        self.engine = self.new_engine()

    def new_engine(self):
        engine = TrimlineEngine()
        engine.hardware = dict(sim.DEMO_HW)
        return engine

    def preview(self):
        return self.engine.preview(str(self.config), "Smooth & steady")

    def test_only_selected_values_and_required_custom_preset_are_written(self):
        original = sim.UserCfg.load(self.config)
        original.set("Graphics/Preset", "HighEnd")
        original.save(self.config)
        before = sim.UserCfg.load(self.config)
        preview = self.preview()
        path = next(row["path"] for row in self.engine.settings_review.changes if row["path"].startswith("Graphics/") and row["path"] != "Graphics/Preset")
        selection = self.engine.select_settings(preview["token"], [fingerprint(path)[:12]])
        preset_id = fingerprint("Graphics/Preset")[:12]
        self.assertIn(preset_id, selection["ids"])
        result = self.engine.apply(preview["token"])
        self.assertEqual(result["changed"], 2)
        after = sim.UserCfg.load(self.config)
        changed = {row["path"] for row in sim.diff_known_settings(before, after)}
        self.assertEqual(changed, {path, "Graphics/Preset"})
        self.assertEqual(after.get("Graphics/Preset"), "Custom")

    def test_empty_duplicate_and_unreviewed_selection_cannot_write(self):
        preview = self.preview()
        self.engine.select_settings(preview["token"], [])
        with self.assertRaises(ValueError): self.engine.apply(preview["token"])
        for ids in (["unknown"], [preview["changes"][0]["id"]] * 2):
            with self.assertRaises(ValueError): self.engine.select_settings(preview["token"], ids)
        self.assertEqual(self.config.read_bytes(), self.original)
        self.assertFalse(sim.list_backups(str(self.config)))

    def test_quick_undo_survives_engine_restart_and_validates_current_file(self):
        self.engine.apply(self.preview()["token"])
        restarted = self.new_engine()
        self.assertTrue(restarted.dashboard(str(self.config))["can_undo"])
        restarted.undo(str(self.config))
        self.assertEqual(self.config.read_bytes(), self.original)
        self.assertFalse(self.new_engine().dashboard(str(self.config))["can_undo"])
        self.engine.apply(self.preview()["token"])
        self.config.write_bytes(self.config.read_bytes() + b"\n")
        self.assertFalse(self.new_engine().dashboard(str(self.config))["can_undo"])
        with self.assertRaises(ValueError): self.new_engine().undo(str(self.config))

    def test_backup_preview_does_not_log_restore_or_remove_quick_undo(self):
        result = self.engine.apply(self.preview()["token"])
        before = self.engine.workspace.history(str(self.config))
        self.engine.backup_preview(str(self.config), result["backup"])
        self.assertEqual(self.engine.workspace.history(str(self.config)), before)
        self.assertTrue(self.new_engine().dashboard(str(self.config))["can_undo"])

    def test_preferences_remember_custom_install_and_do_not_write_simulator(self):
        custom = self.root / "Custom" / "UserCfg.opt"
        custom.parent.mkdir()
        custom.write_bytes(self.original)
        self.engine.save_preferences({"goal": "Best visuals", "traffic": "Low", "selected_path": str(custom)})
        restarted = self.new_engine()
        info = restarted.scan()
        self.assertEqual(info["preferences"]["traffic"], "Low")
        self.assertEqual(info["preferences"]["goal"], "Best visuals")
        self.assertIn(str(custom), [item["path"] for item in info["installs"]])
        self.engine.save_preferences({"remember_simulator": False})
        self.assertEqual(self.new_engine().preferences()["selected_path"], "")
        self.assertEqual(self.config.read_bytes(), self.original)
        self.assertEqual(custom.read_bytes(), self.original)

    def test_bad_preferences_do_not_replace_good_preferences(self):
        before = self.engine.preferences()
        for changes in ({"traffic": "Extreme"}, {"goal": "magic"}, {"remember_simulator": 1}, {"selected_path": "relative.opt"}, {"ai_key": "secret"}):
            with self.assertRaises(ValueError): self.engine.save_preferences(changes)
        self.assertEqual(self.engine.preferences(), before)

    def test_support_report_excludes_paths_keys_profiles_and_flight_notes(self):
        sim.save_profile(sim.build_profile("Private profile", {"Graphics/Terrain/LoDFactor": 1}, note="private flight notes"))
        self.engine.save_preferences({"selected_path": str(self.config)})
        report = self.engine.support_report(str(self.config))
        self.assertIn(sim.VERSION, report)
        self.assertIn(sim.DEMO_HW["gpu"], report)
        self.assertNotIn(str(self.root), report)
        self.assertNotIn("Private profile", report)
        self.assertNotIn("private flight notes", report)

    def test_history_failure_does_not_turn_a_completed_apply_into_failure(self):
        with patch("trimline_workspace.write_json", side_effect=PermissionError("read only history")):
            result = self.engine.apply(self.preview()["token"])
        self.assertGreater(result["changed"], 0)
        self.assertNotEqual(self.config.read_bytes(), self.original)
        self.engine.undo(str(self.config))
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_cleaner_avoids_a_second_reset_when_cache_was_just_rebuilt(self):
        for description in ("My shader cache was just cleared and the flight still stutters", "Stutters since clearing the shader cache", "I rebuilt the shaders but it keeps hitching"):
            with self.subTest(description=description):
                advice = advise_cleanup(description)
                self.assertEqual(advice.intent, OTHER)
                self.assertIn("rebuilt", advice.explanation)

    def test_temporary_windows_lock_is_retried_without_removing_original(self):
        real_replace = os.replace
        calls = []
        locked = PermissionError(13, "temporarily locked")
        locked.winerror = 32
        def replace(source, target):
            if str(target) == str(self.config):
                calls.append(True)
                if len(calls) <= 2:
                    self.assertEqual(self.config.read_bytes(), self.original)
                    raise locked
            return real_replace(source, target)
        with patch.object(sim.os, "replace", side_effect=replace), patch.object(sim.time, "sleep"):
            self.engine.apply(self.preview()["token"])
        self.assertEqual(len(calls), 3)
        self.assertNotEqual(self.config.read_bytes(), self.original)

    def test_external_edit_during_file_lock_is_never_overwritten(self):
        real_replace = os.replace
        changed = self.original + b"\n"
        locked = PermissionError(13, "temporarily locked")
        locked.winerror = 32
        def replace(source, target):
            if str(target) == str(self.config):
                self.config.write_bytes(changed)
                raise locked
            return real_replace(source, target)
        with patch.object(sim.os, "replace", side_effect=replace), patch.object(sim.time, "sleep"):
            with self.assertRaisesRegex(OSError, "changed during review"):
                self.engine.apply(self.preview()["token"])
        self.assertEqual(self.config.read_bytes(), changed)


if __name__ == "__main__":
    unittest.main()
