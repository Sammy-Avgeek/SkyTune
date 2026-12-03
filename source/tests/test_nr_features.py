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
from trimline_dlss5 import read_ini
import trimline_components as components


class NRFeatureTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.root / 'Roaming'), "LOCALAPPDATA": str(self.root / 'Local')}))
        self.enterContext(patch.object(sim, 'sim_running', return_value=False))
        self.cfg = self.root / 'UserCfg.opt'
        shutil.copyfile(Path(__file__).with_name('sample_UserCfg_2024.opt'), self.cfg)
        self.original_cfg = self.cfg.read_bytes()
        self.game = self.root / 'Game'; self.game.mkdir()
        (self.game / 'FlightSimulator2024.exe').write_bytes(b'fixture; never executed')
        self.ini = self.game / 'OptiScaler.ini'
        self.text = '[DlssNr]\r\nEnabled=false\r\nPreset=auto\r\nWorkingScale=1.0\r\nPasses=1\r\nIntensity=auto\r\nLocalStructure=auto\r\nLocalTone=auto\r\nAutoMask=auto\r\nMaxRatio=auto\r\n'
        self.ini.write_bytes(self.text.encode())
        self.engine = TrimlineEngine()
        self.engine.dlss5_attach(str(self.cfg), str(self.ini))

    def test_case_insensitive_keys_preserve_spelling_and_reject_case_duplicate(self):
        self.ini.write_bytes(b'[dlssnr]\r\nenabled=false ; keep\r\npreset=auto\r\n')
        preview = self.engine.dlss5_preview(str(self.cfg), {'Enabled': 'true', 'Preset': '25'})
        self.engine.dlss5_apply(preview['token'])
        self.assertIn(b'enabled=true ; keep\r\npreset=25', self.ini.read_bytes())
        self.ini.write_bytes(b'[DlssNr]\nEnabled=false\nenabled=true\n')
        with self.assertRaises(ValueError): read_ini(str(self.ini), '2024')

    def test_utf16_both_byte_orders_keep_encoding_and_restore_exact_bytes(self):
        for bom, encoding in [(b'\xff\xfe', 'utf-16-le'), (b'\xfe\xff', 'utf-16-be')]:
            original = bom + self.text.encode(encoding)
            self.ini.write_bytes(original)
            preview = self.engine.dlss5_preview(str(self.cfg), {'Preset': '25'})
            self.engine.dlss5_apply(preview['token'])
            self.assertTrue(self.ini.read_bytes().startswith(bom))
            self.assertIn('Preset=25\r\n', self.ini.read_bytes()[2:].decode(encoding))
            undo = self.engine.dlss5_preview(str(self.cfg), restore=True)
            self.engine.dlss5_apply(undo['token'])
            self.assertEqual(self.ini.read_bytes(), original)

    def test_int8_does_not_require_nvidia_runtime_but_needs_selected_weights(self):
        self.ini.write_bytes(self.text.replace('Preset=auto', 'Preset=25').encode())
        (self.game / 'OptiScaler.dll').write_bytes(b'loader; never executed')
        scan = self.engine.dlss5_scan(str(self.cfg))
        self.assertTrue(scan['independent_model']); self.assertFalse(scan['runtime_found'])
        self.assertFalse(scan['model_files_found'])
        self.assertEqual(scan['checks'][2]['state'], 'attention')
        model = self.game / 'OptiScaler/nvfp4/int8/int8_set1.bin'
        model.parent.mkdir(parents=True); model.write_bytes(b'weights presence fixture')
        scan = self.engine.dlss5_scan(str(self.cfg))
        self.assertTrue(scan['model_files_found'])
        self.assertEqual(scan['checks'][2]['state'], 'ready')
        self.assertIn('not required', scan['checks'][1]['detail'])

    def test_runtime_default_and_disabled_state_are_explained(self):
        scan = self.engine.dlss5_scan(str(self.cfg))
        self.assertFalse(scan['independent_model'])
        self.assertIn('runtime is missing', scan['checks'][2]['detail'])
        self.assertIn('off', scan['checks'][3]['detail'])

    def test_looks_survive_restart_are_per_simulator_and_preview_only(self):
        before = self.ini.read_bytes()
        saved = self.engine.nr_save_look(str(self.cfg), ' Cockpit ', {'Preset':'25','Enabled':'true','WorkingScale':'0.65'})
        fresh = TrimlineEngine()
        self.assertEqual(fresh.nr_looks(str(self.cfg))['items'][0]['name'], 'Cockpit')
        review = fresh.nr_review_look(str(self.cfg), saved['id'])
        self.assertEqual(len(review['changes']), 3)
        self.assertEqual(self.ini.read_bytes(), before)
        other = self.root / 'Other.opt'; other.write_bytes(self.original_cfg)
        self.assertEqual(fresh.nr_looks(str(other))['items'], [])
        fresh.dlss5_apply(review['token'])
        undo = fresh.dlss5_preview(str(self.cfg), restore=True); fresh.dlss5_apply(undo['token'])
        self.assertEqual(self.ini.read_bytes(), before)
        self.assertEqual(self.cfg.read_bytes(), self.original_cfg)

    def test_look_preview_uses_current_file_and_stale_write_is_blocked(self):
        saved = self.engine.nr_save_look(str(self.cfg), 'Test', {'Enabled':'true'})
        self.ini.write_bytes(self.ini.read_bytes() + b'; external change\r\n')
        review = self.engine.nr_review_look(str(self.cfg), saved['id'])
        self.ini.write_bytes(self.ini.read_bytes() + b'; another change\r\n')
        with self.assertRaises(ValueError): self.engine.dlss5_apply(review['token'])

    def test_invalid_or_corrupt_looks_are_not_silently_replaced(self):
        for name, values in [('',{'Enabled':'true'}),('x',{}),('x',{'Preset':'999'}),('x',{'OtherKey':'true'}),('x',{'Enabled':True})]:
            with self.assertRaises(ValueError): self.engine.nr_save_look(str(self.cfg), name, values)
        file = self.engine.dlss5.looks_file(str(self.cfg)); file.parent.mkdir(parents=True,exist_ok=True)
        file.write_text('{broken')
        with self.assertRaises(ValueError): self.engine.nr_save_look(str(self.cfg),'safe',{'Enabled':'true'})
        self.assertEqual(file.read_text(), '{broken')

    def test_remove_look_never_changes_renderer_and_missing_controls_are_rejected(self):
        saved = self.engine.nr_save_look(str(self.cfg),'Safe',{'Preset':'25'})
        self.ini.write_bytes(b'[DlssNr]\nEnabled=false\n')
        with self.assertRaises(ValueError): self.engine.nr_review_look(str(self.cfg),saved['id'])
        self.engine.nr_remove_look(str(self.cfg),saved['id'])
        self.assertEqual(self.ini.read_bytes(),b'[DlssNr]\nEnabled=false\n')
        self.assertEqual(self.engine.nr_looks(str(self.cfg))['items'], [])

    def test_denied_apply_preserves_previous_undo(self):
        first = self.engine.dlss5_preview(str(self.cfg), {'Enabled':'true'})
        self.engine.dlss5_apply(first['token'])
        before = self.ini.read_bytes()
        record = next(self.engine.dlss5.directory.glob('*-undo.json')).read_bytes()
        second = self.engine.dlss5_preview(str(self.cfg), {'Preset':'25'})
        real_replace = os.replace
        def deny_renderer(origin, target):
            if Path(target) == self.ini: raise PermissionError('fixture access denied')
            return real_replace(origin,target)
        with patch('os.replace',side_effect=deny_renderer), self.assertRaises(PermissionError):
            self.engine.dlss5_apply(second['token'])
        self.assertEqual(self.ini.read_bytes(), before)
        self.assertEqual(next(self.engine.dlss5.directory.glob('*-undo.json')).read_bytes(), record)
        self.assertTrue(self.engine.dlss5_scan(str(self.cfg))['can_restore'])

    def test_component_inventory_detects_missing_file_and_full_check_detects_tamper(self):
        target = self.root / 'Roaming/SkyTune/components/OptiScaler-NR-v0.10.0'
        from zipfile import ZipFile
        archive = self.root / 'fixture.zip'
        with ZipFile(archive,'w') as package:
            for name in ['OptiScaler.dll','OptiScaler.ini','OptiScaler/nvfp4/int8/model.bin']:
                package.writestr(name,b'fixture')
        components.extract(archive,target)
        self.assertTrue(components.status(True)['verified'])
        (target/'OptiScaler.dll').write_bytes(b'changed')
        self.assertTrue(components.status()['ready'])
        self.assertFalse(components.status(True)['ready'])
        (target/'OptiScaler.dll').unlink()
        self.assertFalse(components.status()['ready'])


if __name__ == '__main__': unittest.main()
