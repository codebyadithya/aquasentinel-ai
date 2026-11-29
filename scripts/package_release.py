"""Build and verify a portable, secret-free source archive."""
from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_NAME = "aquasentinel-ai-mvp-release.zip"
OMIT_DIRS = {
    ".git", ".venv", "venv", "node_modules", "dist", "build", "coverage", "htmlcov",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".cache", ".vite",
    ".turbo", "var", "backups", "tmp", "temp",
}
OMIT_SUFFIXES = {
    ".db", ".sqlite", ".sqlite3", ".tif", ".tiff", ".jp2", ".vrt", ".part", ".log",
    ".pyc", ".zip", ".dump", ".pem", ".key",
}
EXPECTED_TOP_LEVEL = {
    "apps", "firmware", "assets", "docs", "data", "scripts", "packages",
}
EXPECTED_FILES = {
    "README.md", "AGENTS.md", ".env.example", "compose.yaml", "compose.production.yaml",
}
SECRET_PATTERNS = [
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"\b(?:sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{30,})\b"),
]


def included_files() -> list[tuple[Path, str]]:
    result = []
    for base, dirs, names in os.walk(ROOT, topdown=True, followlinks=False):
        parent = Path(base)
        dirs[:] = sorted(d for d in dirs if d.lower() not in OMIT_DIRS and not (parent / d).is_symlink())
        for name in names:
            path = parent / name
            relative = path.relative_to(ROOT)
            low = name.lower()
            if not path.is_file() or path.is_symlink() or low == ARCHIVE_NAME.lower() or low.endswith(".sha256"):
                continue
            if any(part.lower() in OMIT_DIRS for part in relative.parts):
                continue
            if relative.parts[0] == "data" and name.lower() != "readme.md":
                continue
            if low == ".env" or (low.startswith(".env.") and low != ".env.example"):
                continue
            if low == "secrets.h" or ("secret" in low and low != "secrets.example.h") or "credential" in low:
                continue
            if path.suffix.lower() in OMIT_SUFFIXES or low.endswith((".tar.gz", ".safe")):
                continue
            result.append((path, relative.as_posix()))
    return result


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    archive = ROOT / ARCHIVE_NAME
    checksum = ROOT / f"{ARCHIVE_NAME}.sha256"
    files = included_files()
    names = {relative for _, relative in files}
    missing = sorted(EXPECTED_FILES - names)
    if missing:
        print("Required project entries are missing: " + ", ".join(missing), file=sys.stderr)
        return 1
    for path, relative in files:
        if relative.endswith((".py", ".ts", ".tsx", ".js", ".ino", ".h", ".toml", ".yaml", ".yml")):
            content = path.read_bytes()
            if any(pattern.search(content) for pattern in SECRET_PATTERNS):
                print(f"Potential embedded credential material in source file: {relative}", file=sys.stderr)
                return 1
    with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=6) as output:
        for path, relative in files:
            output.write(path, relative)
    with ZipFile(archive) as result:
        corrupt = result.testzip()
        archive_names = set(result.namelist())
        top_levels = {Path(name).parts[0] for name in archive_names if Path(name).parts}
        forbidden = [
            name for name in archive_names
            if any(part.lower() in OMIT_DIRS for part in Path(name).parts)
            or Path(name).suffix.lower() in OMIT_SUFFIXES
            or Path(name).name.lower() in {".env", "secrets.h"}
            or (Path(name).name.lower().startswith(".env.") and Path(name).name.lower() != ".env.example")
        ]
    if corrupt or forbidden or (EXPECTED_TOP_LEVEL - top_levels):
        archive.unlink(missing_ok=True)
        print(f"Archive verification failed: corrupt={corrupt}, forbidden={forbidden[:8]}, missing={sorted(EXPECTED_TOP_LEVEL-top_levels)}", file=sys.stderr)
        return 1
    checksum.write_text(f"{sha256(archive)}  {archive.name}\n", encoding="ascii")
    print(f"Archive: {archive}")
    print(f"Bytes: {archive.stat().st_size}")
    print(f"Members: {len(archive_names)}")
    print(f"SHA-256: {sha256(archive)}")
    print("Integrity: passed")
    print("Excluded secrets/runtime/private data: none found in archive")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
