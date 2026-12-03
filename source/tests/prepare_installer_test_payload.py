"""Provide Go's embed input for unit tests in a source-only checkout.

This is deliberately not an installable app. Installer tests create their own
packages; build_desktop.ps1 replaces this file with the real release payload.
An existing generated payload is always preserved.
"""
from pathlib import Path
from zipfile import ZipFile


payload = Path(__file__).resolve().parents[1] / "wizard/payload/SkyTune.zip"
payload.parent.mkdir(parents=True, exist_ok=True)
try:
    with payload.open("xb") as stream, ZipFile(stream, "w") as archive:
        archive.writestr("TEST-FIXTURE.txt", "Go unit-test embed fixture. Not an installable SkyTune package.\n")
except FileExistsError:
    print("Existing installer payload preserved.")
else:
    print("Created test-only embed fixture. Run build_desktop.ps1 for a real installer.")
