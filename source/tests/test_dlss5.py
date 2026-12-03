import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimline_engine import TrimlineEngine, sim
from trimline_dlss5 import read_ini


class Dlss5Tests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.root / "Roaming"), "LOCALAPPDATA": str(self.root / "Local")}))
        self.enterContext(patch.object(sim, "sim_running", return_value=False))
        self.cfg = self.root / "UserCfg.opt"
        shutil.copyfile(Path(__file__).with_name("sample_UserCfg_2024.opt"), self.cfg)
        self.original_cfg = self.cfg.read_bytes()
        self.game = self.root / "Game"
        self.game.mkdir()
        (self.game / "FlightSimulator2024.exe").write_bytes(b"fixture, never executed")
        self.ini = self.game / "OptiScaler.ini"
        self.original = b'\xef\xbb\xbf; keep comments\r\n[DlssNr]\r\nEnabled=false ; keep note\r\nRunBeforeSR=auto\r\nWorkingScale=1.0\r\nPasses=1\r\nTransferStrength=1.0\r\nColourStrength=1.0\r\nOtherKey=unchanged\r\n[Other]\r\nEnabled=true\r\n'
        self.ini.write_bytes(self.original)
        self.engine = TrimlineEngine()
        self.engine.dlss5_attach(str(self.cfg), str(self.ini))

    def preview(self, values=None):
        return self.engine.dlss5_preview(str(self.cfg), values or {"Enabled": "true", "WorkingScale": "0.65"})

    def test_preview_is_read_only_and_apply_preserves_comments_other_keys_and_simulator(self):
        result = self.preview()
        self.assertEqual(len(result["changes"]), 2)
        self.assertEqual(self.ini.read_bytes(), self.original)
        self.engine.dlss5_apply(result["token"])
        data = self.ini.read_bytes()
        self.assertIn(b'Enabled=true ; keep note\r\n', data)
        self.assertIn(b'WorkingScale=0.65\r\n', data)
        self.assertIn(b'OtherKey=unchanged\r\n[Other]\r\nEnabled=true', data)
        self.assertTrue(data.startswith(b'\xef\xbb\xbf'))
        self.assertEqual(self.cfg.read_bytes(), self.original_cfg)
        fresh = TrimlineEngine()
        self.assertTrue(fresh.dlss5_scan(str(self.cfg))["can_restore"])
        result = fresh.dlss5_preview(str(self.cfg), restore=True)
        fresh.dlss5_apply(result["token"])
        self.assertEqual(self.ini.read_bytes(), self.original)

    def test_running_simulator_and_unknown_status_block_writes(self):
        result = self.preview()
        for running in (True, None):
            with patch.object(sim, "sim_running", return_value=running), self.assertRaises(ValueError):
                self.engine.dlss5_apply(result["token"])
        self.assertEqual(self.ini.read_bytes(), self.original)

    def test_changed_file_invalidates_preview_and_undo(self):
        result = self.preview()
        self.ini.write_bytes(self.original + b'; external edit\r\n')
        with self.assertRaises(ValueError): self.engine.dlss5_apply(result["token"])
        self.assertFalse(self.engine.dlss5_scan(str(self.cfg))["can_restore"])

    def test_invalid_values_and_unlisted_fields_cannot_write(self):
        for values in ({"Enabled": "true\nOtherKey=bad"}, {"WorkingScale": "nan"}, {"OtherKey": "changed"}, {"Passes": []}):
            with self.assertRaises(ValueError): self.preview(values)
        self.assertEqual(self.ini.read_bytes(), self.original)

    def test_wrong_edition_and_duplicate_sections_are_rejected(self):
        with self.assertRaises(ValueError): read_ini(str(self.ini), "2020")
        for suffix in (b'\r\n[DlssNr]\r\nEnabled=false', b'\r\n[dlssnr]\r\nEnabled=true'):
            self.ini.write_bytes(self.original + suffix)
            with self.assertRaises(ValueError): self.engine.dlss5_attach(str(self.cfg), str(self.ini))
        self.ini.write_bytes(b'[DlssNr]\nEnabled=false\nEnabled=true\n')
        with self.assertRaises(ValueError): self.engine.dlss5_attach(str(self.cfg), str(self.ini))

    def test_missing_fields_are_not_fabricated_and_empty_preview_cannot_apply(self):
        self.ini.write_bytes(b'[DlssNr]\nEnabled=false\n')
        result = self.engine.dlss5_scan(str(self.cfg))
        self.assertEqual([row["key"] for row in result["controls"]], ["Enabled"])
        result = self.preview({"Enabled": "keep"})
        self.assertEqual(result["changes"], [])
        with self.assertRaises(ValueError): self.engine.dlss5_apply(result["token"])

    def test_link_is_per_simulator_and_never_claims_live_output(self):
        scan = TrimlineEngine().dlss5_scan(str(self.cfg))
        self.assertIn("unverified", scan["message"])
        other = self.root / 'Other.opt'
        shutil.copyfile(self.cfg, other)
        self.assertFalse(self.engine.dlss5_scan(str(other))["linked"])

    def test_tampered_backup_cannot_restore(self):
        self.engine.dlss5_apply(self.preview()["token"])
        backup = next(self.engine.dlss5.directory.glob('*.ini'))
        backup.write_bytes(b'tampered')
        self.assertFalse(self.engine.dlss5_scan(str(self.cfg))["can_restore"])
        with self.assertRaises(ValueError): self.engine.dlss5_preview(str(self.cfg), restore=True)


if __name__ == '__main__': unittest.main()
