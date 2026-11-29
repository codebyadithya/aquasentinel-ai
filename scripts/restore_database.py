"""Restore a PostgreSQL dump into a newly created database only."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_NAME = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,62}$")


def run(command: list[str]) -> None:
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode:
        raise RuntimeError(f"Restore command failed (exit {result.returncode})")


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python scripts/restore_database.py <dump-file> <new-database-name>", file=sys.stderr)
        return 2
    dump = Path(sys.argv[1]).expanduser().resolve()
    target = sys.argv[2]
    if not dump.is_file() or not DB_NAME.fullmatch(target):
        print("Provide an existing dump file and a valid new database name.", file=sys.stderr)
        return 2
    remote = f"/tmp/aquasentinel-restore-{target}.dump"
    try:
        run(["docker", "compose", "cp", str(dump), f"db:{remote}"])
        run(["docker", "compose", "exec", "-T", "db", "sh", "-c", f'createdb -U "$POSTGRES_USER" {target}'])
        run(["docker", "compose", "exec", "-T", "db", "sh", "-c", f'pg_restore --exit-on-error --no-owner -U "$POSTGRES_USER" -d {target} {remote}'])
    except (OSError, RuntimeError) as exc:
        print(f"Restore stopped ({type(exc).__name__}). The existing configured database was not overwritten.", file=sys.stderr)
        return 1
    finally:
        subprocess.run(["docker", "compose", "exec", "-T", "db", "sh", "-c", f"rm -f {remote}"], cwd=ROOT, capture_output=True, check=False)
    print(f"Restored to new database '{target}'. Review it before changing application configuration.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
