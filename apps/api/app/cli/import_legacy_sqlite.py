from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database.session import get_session_factory
from app.services.legacy_sqlite_import import (
    LegacySchemaError,
    inspect_legacy_schema,
    run_legacy_import,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect and explicitly import legacy sensor readings into PostgreSQL."
    )
    parser.add_argument("--sqlite-path", required=True, type=Path, help="SQLite source path (read-only)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Validate and count records without writing")
    mode.add_argument("--apply", action="store_true", help="Import records into the configured PostgreSQL database")
    parser.add_argument("--batch-size", type=int, default=250)
    parser.add_argument("--inspect-only", action="store_true", help="Print discovered SQLite schema and stop")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        schema = inspect_legacy_schema(args.sqlite_path)
        if args.inspect_only:
            print(json.dumps(schema, indent=2))
            return 0
        summary = run_legacy_import(
            args.sqlite_path,
            dry_run=args.dry_run,
            session_factory=None if args.dry_run else get_session_factory(),
            batch_size=args.batch_size,
        )
        print(json.dumps(summary.as_dict(dry_run=args.dry_run), indent=2))
        return 0
    except (OSError, ValueError, LegacySchemaError, ValidationError, RuntimeError, SQLAlchemyError) as exc:
        # Deliberately avoid logging SQLAlchemy URLs or environment settings.
        print(f"Legacy import stopped: {type(exc).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
