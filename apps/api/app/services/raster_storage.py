from __future__ import annotations

import hashlib
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings


@dataclass(frozen=True)
class StoredFile:
    storage_key: str
    size_bytes: int
    sha256: str


class LocalRasterStorage:
    """Private local filesystem storage; callers persist opaque storage keys."""

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root or settings.aquasentinel_storage_root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, storage_key: str) -> Path:
        candidate = (self.root / storage_key).resolve()
        if not candidate.is_relative_to(self.root):
            raise ValueError("Invalid storage key")
        return candidate

    def new_key(self, category: str, suffix: str) -> str:
        if category not in {"downloads", "rasters", "environmental", "staging"}:
            raise ValueError("Unsupported storage category")
        safe_suffix = suffix if suffix in {".zip", ".tif", ".tiff", ".bin"} else ".bin"
        return f"{category}/{uuid.uuid4().hex}{safe_suffix}"

    def stage_path(self, suffix: str = ".bin") -> Path:
        path = self.path_for(self.new_key("staging", suffix))
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def promote(self, temporary_path: Path, storage_key: str) -> StoredFile:
        destination = self.path_for(storage_key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.replace(temporary_path, destination)
        digest = hashlib.sha256()
        size = 0
        with destination.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                size += len(chunk)
                digest.update(chunk)
        return StoredFile(storage_key, size, digest.hexdigest())
