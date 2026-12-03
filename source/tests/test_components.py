import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import trimline_components as components


class ComponentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.root / "Roaming")}))

    def archive(self, name="OptiScaler.dll"):
        file = self.root / "components.zip"
        with ZipFile(file, "w") as package:
            package.writestr(name, b"component")
            package.writestr("OptiScaler.ini", b"[DlssNr]\nEnabled=false\n")
            package.writestr("OptiScaler/nvfp4/int8/model.bin", b"model")
        return file

    def test_rejects_traversal_and_windows_paths(self):
        for name in ("../outside.dll", "C:/outside.dll", "..\\outside.dll"):
            with self.assertRaises(ValueError): components.extract(self.archive(name), self.root / "out")
        self.assertFalse((self.root / "outside.dll").exists())

    def test_extract_and_integrity_reject_tampered_files(self):
        target = self.root / "out"
        components.extract(self.archive(), target)
        components.verify(target)
        (target / "OptiScaler.dll").write_bytes(b"changed")
        with self.assertRaises(ValueError): components.verify(target)

    def test_download_is_checked_and_cached_files_are_reused(self):
        archive = self.archive()
        with archive.open("rb") as stream: digest = hashlib.file_digest(stream, "sha256").hexdigest()
        response = archive.open("rb")
        response.status, response.url = 200, components.URL
        progress = []
        with patch.object(components, "SHA256", digest), patch.object(components, "SIZE", archive.stat().st_size), patch.object(components.urllib.request, "urlopen", return_value=response) as download:
            self.assertTrue(components.prepare(lambda *event: progress.append(event))["ready"])
            self.assertTrue(components.prepare()["reused"])
            self.assertEqual(download.call_count, 1)
        self.assertEqual({event[0] for event in progress}, {"download", "extract", "verify"})
        self.assertTrue(all(0 < done <= total for _, done, total in progress))
        for phase in ("download", "extract", "verify"):
            events = [event for event in progress if event[0] == phase]
            self.assertEqual(events[-1][1], events[-1][2])

    def test_bad_checksum_never_publishes_components(self):
        archive = self.archive()
        response = archive.open("rb")
        response.status, response.url = 200, components.URL
        with patch.object(components, "SIZE", archive.stat().st_size), patch.object(components.urllib.request, "urlopen", return_value=response):
            with self.assertRaises(ValueError): components.prepare()
        self.assertFalse((self.root / "Roaming/SkyTune/components/OptiScaler-NR-v0.10.0").exists())


if __name__ == "__main__": unittest.main()
