"""Run local, non-destructive MVP release checks and summarize each result."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
NPM = shutil.which("npm.cmd") or shutil.which("npm") or "npm.cmd"
PYTEST_TEMP = ROOT / ".release-test-tmp"
PYTEST_TEMP.mkdir(exist_ok=True)
checks: list[tuple[str, list[str], bool]] = [
    ("Python compile", [PYTHON, "-m", "compileall", "-q", "apps/api/app", "apps/api/migrations", "apps/api/tests", "apps/worker/worker", "apps/worker/tests", "scripts"], True),
    ("Backend and worker tests", [PYTHON, "-m", "pytest", "-p", "no:cacheprovider", "--basetemp", str(PYTEST_TEMP), "apps/api/tests", "apps/worker/tests", "-q"], True),
    ("Python dependency consistency", [PYTHON, "-m", "pip", "check"], True),
    ("Alembic head", [PYTHON, "-m", "alembic", "-c", "apps/api/alembic.ini", "heads"], True),
    ("Frontend tests", [NPM, "run", "test"], True),
    ("TypeScript", [NPM, "run", "typecheck"], True),
    ("ESLint", [NPM, "run", "lint"], True),
    ("Production frontend build", [NPM, "run", "build"], True),
    ("Formatting", [NPM, "run", "format:check"], True),
]


def run(name: str, command: list[str], required: bool) -> tuple[str, bool | None]:
    try:
        result = subprocess.run(command, cwd=ROOT, text=True, timeout=900, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"[{name}] {'FAIL' if required else 'SKIP'}: {type(exc).__name__}")
        return name, not required
    ok = result.returncode == 0
    if name == "Alembic head" and ok:
        output = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=30, check=False).stdout
        heads = [line for line in output.splitlines() if "(head)" in line]
        ok = len(heads) == 1
    print(f"[{name}] {'PASS' if ok else 'FAIL'}")
    return name, ok


def main() -> int:
    results = [run(*check) for check in checks]
    if shutil.which("ruff"):
        results.append(run("Ruff", ["ruff", "check", "apps/api/app", "apps/api/migrations", "apps/worker/worker", "scripts"], True))
    else:
        print("[Ruff] SKIP: executable not installed in this environment")
    if shutil.which("pip-audit"):
        results.append(run("pip-audit", ["pip-audit", "-r", "apps/api/requirements.lock"], False))
    else:
        print("[pip-audit] SKIP: executable not installed")
    if os.getenv("AQUASENTINEL_RUN_NETWORK_AUDITS") == "1":
        results.append(run("npm audit", [NPM, "audit", "--omit=dev"], False))
    else:
        print("[npm audit] SKIP: set AQUASENTINEL_RUN_NETWORK_AUDITS=1 to enable network-backed audit")
    failed = [name for name, ok in results if ok is False]
    print(f"Release checks: {len(results) - len(failed)} passed/optional, {len(failed)} failed")
    if failed:
        print("Failed: " + ", ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
