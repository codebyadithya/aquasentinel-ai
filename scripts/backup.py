"""Stream database and private raster-volume backups to local files."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def stream(command: list[str], destination: Path) -> None:
    with destination.open("xb") as output:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert process.stdout is not None
        shutil.copyfileobj(process.stdout, output, length=1024 * 1024)
        stderr = process.stderr.read() if process.stderr else b""
        status = process.wait()
        if status:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"Backup command failed with exit {status}: {stderr.decode(errors='replace')[:500]}")


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main() -> int:
    output_dir = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else ROOT / "backups"
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    db_file = output_dir / f"aquasentinel-db-{stamp}.dump"
    raster_file = output_dir / f"aquasentinel-raster-{stamp}.tar.gz"
    database_command = ["docker", "compose", "exec", "-T", "db", "sh", "-c", 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc']
    raster_command = ["docker", "compose", "run", "--rm", "--no-deps", "--entrypoint", "tar", "worker", "-czf", "-", "-C", "/var/aquasentinel", "."]
    try:
        stream(database_command, db_file)
        stream(raster_command, raster_file)
        manifest = output_dir / f"aquasentinel-backup-{stamp}.sha256"
        manifest.write_text(f"{digest(db_file)}  {db_file.name}\n{digest(raster_file)}  {raster_file.name}\n", encoding="ascii")
    except (OSError, RuntimeError) as exc:
        db_file.unlink(missing_ok=True)
        raster_file.unlink(missing_ok=True)
        print(f"Backup failed ({type(exc).__name__}). Existing source data was not modified.", file=sys.stderr)
        return 1
    print(f"Database dump: {db_file}")
    print(f"Raster volume: {raster_file}")
    print(f"Checksums: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
