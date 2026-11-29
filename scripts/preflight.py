"""Read-only local readiness diagnostics. Never provisions or mutates services."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))


def command_version(command: str, args: list[str]) -> tuple[str | None, str | None]:
    executable = shutil.which(command)
    if not executable:
        return None, None
    try:
        result = subprocess.run([executable, *args], capture_output=True, text=True, timeout=8, check=False)
        output = (result.stdout or result.stderr).strip().splitlines()
        return (output[0] if output else "available"), None
    except (OSError, subprocess.TimeoutExpired):
        return "available", "version check failed"


def main() -> int:
    report: dict[str, dict[str, str]] = {"required": {}, "optional": {}, "scientific_data": {}}
    py = sys.version_info
    report["required"]["python"] = "available" if (3, 12) <= (py.major, py.minor) < (3, 14) else f"unsupported ({py.major}.{py.minor})"
    for tool in ("node", "npm", "docker"):
        args = ["--version"]
        version, error = command_version(tool, args)
        group = "required" if tool in {"node", "npm"} else "optional"
        report[group][tool] = version or "unavailable"
        if error:
            report[group][f"{tool}_diagnostic"] = error

    try:
        from app.core.config import settings
    except Exception as exc:  # report import failure without secrets or tracebacks
        report["required"]["api_configuration"] = f"unavailable ({type(exc).__name__})"
        settings = None

    database_url = settings.database_url.get_secret_value() if settings and settings.database_url else ""
    if database_url:
        try:
            from alembic.config import Config
            from alembic.script import ScriptDirectory
            from sqlalchemy import create_engine, inspect, text

            engine = create_engine(database_url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                postgis = connection.execute(text("SELECT PostGIS_Full_Version()" )).scalar_one_or_none()
                inspector = inspect(connection)
                current = connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all() if inspector.has_table("alembic_version") else []
            alembic_config = Config(str(ROOT / "apps" / "api" / "alembic.ini"))
            heads = ScriptDirectory.from_config(alembic_config).get_heads()
            engine.dispose()
            report["required"]["database_postgis"] = "connected" if postgis else "postgres_connected_postgis_missing"
            report["required"]["migration_state"] = "at_head" if len(heads) == 1 and current == heads else ("not_applied" if not current else "revision_mismatch")
        except Exception as exc:
            report["required"]["database_postgis"] = f"unavailable ({type(exc).__name__})"
    else:
        report["required"]["database_postgis"] = "configuration_required"

    root_lock = ROOT / "apps" / "api" / "alembic.ini"
    report["required"]["alembic_config"] = "available" if root_lock.is_file() else "missing"
    for module, label in (("pyproj", "projected_distance"), ("rasterio", "rasterio"), ("osgeo", "gdal_python_bindings")):
        report["optional"][label] = "available" if importlib.util.find_spec(module) else "dependency_blocked"
    if settings:
        snap = settings.snap_gpt_path
        snap_ok = bool(snap and (Path(snap).is_file() if os.path.sep in snap or "/" in snap else shutil.which(snap)))
        report["optional"]["snap_gpt"] = "available" if snap_ok else "dependency_blocked"
        cdse_ready = bool(settings.cdse_username and settings.cdse_username.get_secret_value() and settings.cdse_password and settings.cdse_password.get_secret_value())
        ai_ready = bool(settings.ai_provider == "openai" and settings.openai_api_key and settings.openai_api_key.get_secret_value())
        report["optional"]["cdse_product_download"] = "configured" if cdse_ready else "configuration_required"
        report["optional"]["ai_provider"] = "configured" if ai_ready else "disabled_or_unconfigured"
        storage = Path(settings.aquasentinel_storage_root).expanduser()
        report["optional"]["storage_directory"] = "available_and_writable" if storage.is_dir() and os.access(storage, os.W_OK) else "not_created_or_not_writable"
    report["optional"]["frontend_map_style"] = "configured" if os.getenv("VITE_MAP_STYLE_URL") or (ROOT / ".env").is_file() else "using_safe_default"
    report["scientific_data"]["operational_aoi"] = "not_verified_by_preflight"
    report["scientific_data"]["regional_field_validation"] = "not_verified_by_preflight"
    node_match = re.search(r"(\d+)\.(\d+)\.(\d+)", report["required"].get("node", ""))
    npm_match = re.search(r"(\d+)\.(\d+)\.(\d+)", report["required"].get("npm", ""))
    report["required"]["node_minimum"] = "available" if node_match and tuple(map(int, node_match.groups())) >= (22, 12, 0) else "unsupported_or_unavailable"
    report["required"]["npm_minimum"] = "available" if npm_match and tuple(map(int, npm_match.groups())) >= (10, 9, 0) else "unsupported_or_unavailable"
    required_ok = (
        all(report["required"].get(key) == "available" for key in ("python", "node_minimum", "npm_minimum", "alembic_config"))
        and report["required"].get("database_postgis") == "connected"
        and report["required"].get("migration_state") == "at_head"
    )
    print(json.dumps(report, indent=2))
    return 0 if required_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
