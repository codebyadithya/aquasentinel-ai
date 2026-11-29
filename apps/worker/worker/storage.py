from __future__ import annotations

import shutil
import zipfile
from pathlib import Path, PurePosixPath

from app.services.raster_storage import LocalRasterStorage, StoredFile

MAX_ARCHIVE_FILES = 60_000
MAX_UNPACKED_BYTES = 120_000_000_000
MAX_COMPRESSION_RATIO = 500


class UnsafeArchiveError(ValueError):
    pass


def extract_zip_safely(archive: Path, destination: Path) -> list[Path]:
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    total_declared = 0
    with zipfile.ZipFile(archive) as zipped:
        infos = zipped.infolist()
        if len(infos) > MAX_ARCHIVE_FILES:
            raise UnsafeArchiveError("Archive contains too many entries")
        for info in infos:
            relative = PurePosixPath(info.filename.replace("\\", "/"))
            mode = (info.external_attr >> 16) & 0o170000
            if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
                raise UnsafeArchiveError("Archive contains an unsafe path")
            if mode == 0o120000:
                raise UnsafeArchiveError("Archive symlinks are not accepted")
            if info.is_dir():
                continue
            total_declared += info.file_size
            if total_declared > MAX_UNPACKED_BYTES:
                raise UnsafeArchiveError("Archive exceeds the unpacked-size limit")
            if info.file_size and info.compress_size == 0:
                raise UnsafeArchiveError("Archive has an invalid compression ratio")
            if info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
                raise UnsafeArchiveError("Archive exceeds the compression-ratio limit")
            target = (destination / Path(*relative.parts)).resolve()
            if not target.is_relative_to(destination):
                raise UnsafeArchiveError("Archive path escapes its extraction directory")
            target.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with zipped.open(info) as source, target.open("xb") as output:
                while chunk := source.read(1024 * 1024):
                    written += len(chunk)
                    if written > info.file_size or written > MAX_UNPACKED_BYTES:
                        raise UnsafeArchiveError("Archive entry exceeded its declared size")
                    output.write(chunk)
            if written != info.file_size:
                raise UnsafeArchiveError("Archive entry size did not match its directory record")
            extracted.append(target)
    return extracted


def remove_tree(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


__all__ = ["LocalRasterStorage", "StoredFile", "UnsafeArchiveError", "extract_zip_safely", "remove_tree"]
