"""Prepare the pinned upstream NR package without touching simulator files."""
from hashlib import file_digest, sha256
import json
import os
import re
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
import urllib.request
from zipfile import ZipFile

import msfs_tweaker as sim

SHA256 = "e076a711d686b13a7d615f565f937d2d83a4ffd96690cb2c576548663212ad77"
SIZE = 1126152023
URL = "https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass/releases/download/v0.10.0/OptiScaler-NR-v0.10.0.zip"


def inventory(folder):
    if sim._redirected_cache_root(folder):
        raise ValueError("Choose the component folder directly.")
    manifest = folder / "skytune-components.json"
    if sim._redirected_cache_root(manifest) or manifest.stat().st_size > 262144:
        raise ValueError("Invalid NR manifest.")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("archive_sha256") != SHA256 or data.get("version") != "0.10.0" or
            not isinstance(data.get("files"), dict) or not 1 <= len(data["files"]) <= 5000 or
            not {"OptiScaler.dll", "OptiScaler.ini"}.issubset(data["files"]) or
            not any(name.startswith("OptiScaler/nvfp4/int8/") for name in data["files"])):
        raise ValueError("Invalid NR manifest.")
    for expected in data["files"].values():
        if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
            raise ValueError("Invalid NR file checksum.")
    return data["files"]


def verify(folder, progress=None, checksums=True):
    files = inventory(folder)
    for index, (name, expected) in enumerate(files.items(), 1):
        file = destination(folder, name)
        if sim._redirected_cache_root(file) or not file.is_file():
            raise ValueError("An NR component is missing or redirected.")
        if checksums:
            with file.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("An NR component changed. Follow the manual NR recovery guide.")
        if progress:
            progress("verify", index, len(files))
    return len(files)


def status(checksums=False):
    folder = Path(sim.skytune_data_dir()) / "components" / "OptiScaler-NR-v0.10.0"
    try:
        count = verify(folder, checksums=checksums)
        return {"ready": True, "verified": checksums, "files": count,
                "message": f"{count} prepared NR files " + ("passed SHA-256 verification." if checksums else "found. Use Verify files to check their contents.")}
    except (OSError, ValueError, TypeError, RecursionError) as error:
        return {"ready": False, "verified": False, "files": 0,
                "message": "Prepared NR files are missing, incomplete or changed. Run setup again or follow the manual guide."}


def destination(folder, name):
    if not isinstance(name, str):
        raise ValueError("Invalid NR package path.")
    name = name.replace("\\", "/")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or ":" in name or not path.parts or os.path.isreserved(name.rstrip("/")):
        raise ValueError("Invalid NR package path.")
    return folder.joinpath(*path.parts)


def extract(archive, folder, progress=None):
    hashes, seen, total = {}, set(), 0
    with ZipFile(archive) as package:
        expanded_size = sum(item.file_size for item in package.infolist())
        completed = 0
        for item in package.infolist():
            name = item.filename.replace("\\", "/").rstrip("/")
            file = destination(folder, name)
            if name.casefold() in seen or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError("Duplicate or redirected NR package entry.")
            seen.add(name.casefold())
            total += item.file_size
            if total > 4 * 1024**3:
                raise ValueError("NR components exceed 4 GB.")
            if item.is_dir():
                file.mkdir(parents=True, exist_ok=True)
                continue
            file.parent.mkdir(parents=True, exist_ok=True)
            digest, count = sha256(), 0
            with package.open(item) as source, file.open("xb") as output:
                while block := source.read(1024 * 1024):
                    count += len(block)
                    if count > item.file_size:
                        raise ValueError("Unexpected NR component size.")
                    output.write(block)
                    digest.update(block)
                    completed += len(block)
                    if progress:
                        progress("extract", completed, expanded_size)
            if count != item.file_size:
                raise ValueError("Incomplete NR component.")
            hashes[name] = digest.hexdigest()
    for name in ("OptiScaler.dll", "OptiScaler.ini", "OptiScaler/nvfp4/int8"):
        if not (folder / name).exists():
            raise ValueError("The NR package is incomplete.")
    (folder / "skytune-components.json").write_text(json.dumps(
        {"version": "0.10.0", "archive_sha256": SHA256, "files": hashes}), encoding="utf-8")


def prepare(progress=None):
    root = Path(sim.skytune_data_dir()) / "components"
    root.mkdir(parents=True, exist_ok=True)
    if sim._redirected_cache_root(root):
        raise ValueError("The NR component folder is redirected.")
    target = root / "OptiScaler-NR-v0.10.0"
    if target.exists():
        verify(target, progress)
        return {"ready": True, "reused": True}
    with tempfile.TemporaryDirectory(prefix=".nr-stage-", dir=root) as temporary:
        stage = Path(temporary)
        archive = stage / "download.zip"
        request = urllib.request.Request(URL, headers={"User-Agent": f"SkyTune/{sim.VERSION}"})
        digest, total = sha256(), 0
        with urllib.request.urlopen(request, timeout=60) as response, archive.open("xb") as output:
            if response.status != 200 or not response.url.startswith("https://"):
                raise ValueError("The NR download server did not return a valid package.")
            while block := response.read(1024 * 1024):
                total += len(block)
                if total > SIZE:
                    raise ValueError("The NR download exceeds its expected size.")
                output.write(block)
                digest.update(block)
                if progress:
                    progress("download", total, SIZE)
        if total != SIZE or digest.hexdigest() != SHA256:
            raise ValueError("NR package verification failed. Follow the manual installation guide.")
        unpacked = stage / "files"
        extract(archive, unpacked, progress)
        verify(unpacked, progress)
        os.rename(unpacked, target)
    return {"ready": True, "reused": False}
