"""Package the application and verify the archive against its source files."""
from __future__ import annotations

import hashlib
from pathlib import Path
import zipfile

from cmuniscout import __version__


def main():
    root = Path(__file__).resolve().parent
    name = f"CMUniScout-v{__version__}"
    target = root / f"{name}.zip"
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite existing release: {target}")
    files = [root / filename for filename in (
        "README.md", "LICENSE", "RELEASE-NOTES.txt", "Start-CMUniScout.ps1",
        "SCOUT.md", "SCOUT_ARCHITECTURE.md", "BOSS_ATTRIBUTE_MAPPING.md", "RATING_BENCHMARK.md",
        "THIRD_PARTY_NOTICES.md", "extract_boss0102.py", "unpack_cm0102_sav.py",
        "package_cmuniscout.py",
    )]
    for directory, extensions in (("cmuniscout", {".py", ".html", ".css", ".js"}), ("tests", {".py", ".cjs"})):
        files.extend(path for path in sorted((root / directory).rglob("*"))
                     if path.is_file() and path.suffix in extensions and "__pycache__" not in path.parts)
    missing = [str(path) for path in files if not path.is_file()]
    if missing:
        raise FileNotFoundError(missing)
    expected = {f"{name}/{path.relative_to(root).as_posix()}": path for path in files}
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for archived, path in sorted(expected.items()):
            archive.write(path, archived)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None, "ZIP integrity check failed"
        assert set(archive.namelist()) == set(expected), "Package file list differs"
        for archived, path in expected.items():
            assert archive.read(archived) == path.read_bytes(), f"Source mismatch: {archived}"
    checksum = hashlib.sha256(target.read_bytes()).hexdigest()
    print(f"Created: {target}")
    print(f"Files: {len(files)}; size: {target.stat().st_size:,} bytes")
    print(f"SHA-256: {checksum}")


if __name__ == "__main__":
    main()
