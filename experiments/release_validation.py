import sys
import os
import io
import re
import json
import hashlib
import unittest
import subprocess
import py_compile
import platform

from pathlib import Path
from datetime import datetime, timezone
from importlib.metadata import version

root = Path.cwd()
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
destination = root / "results" / "validation"
destination.mkdir(parents=True, exist_ok=True)

def run_command(command):
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )

        return {
            "returncode": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }

    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"returncode": -1, "error": str(exc)}


print("Checking Python source compilation...")

compiled = []

for directory in ("src", "tests", "experiments", "demo"):
    for path in (root / directory).rglob("*.py"):
        py_compile.compile(str(path), doraise=True)
        compiled.append(path.relative_to(root).as_posix())

print(f"Compiled {len(compiled)} Python files.")

stream = io.StringIO()

suite = unittest.defaultTestLoader.discover(
    str(root / "tests"),
    pattern="test_*.py",
)

result = unittest.TextTestRunner(
    stream=stream,
    verbosity=2,
).run(suite)

test_log = stream.getvalue()

print(test_log)

(destination / f"test_run_{stamp}.txt").write_text(
    test_log,
    encoding="utf-8",
)

failed = len(result.failures)
errors = len(result.errors)
skipped = len(result.skipped)

passed = (
    result.testsRun
    - failed
    - errors
    - skipped
    - len(result.expectedFailures)
    - len(result.unexpectedSuccesses)
)

docker = run_command([
    "docker", "info", "--format", "{{.ServerVersion}}"
])

image = run_command([
    "docker", "image", "inspect",
    "python:3.12-alpine",
    "--format", "{{.Id}}",
])

reports = []

for path in sorted(
    (root / "results" / "raw").glob("EXP-*.json")
):
    try:
        data = json.loads(
            path.read_text(encoding="utf-8-sig")
        )
    except (ValueError, OSError):
        continue

    if not isinstance(data, dict):
        continue

    reports.append({
        "filename": path.name,
        "experiment_id": data.get("experiment_id"),
        "status": data.get("status"),
        "sha256": hashlib.sha256(
            path.read_bytes()
        ).hexdigest(),
    })

verified = [
    r for r in reports
    if r["experiment_id"] == "EXP-010"
    and r["status"] == "verified"
]

required_ui = [
    "demo/server.py",
    "demo/static/index.html",
    "demo/static/app.css",
    "demo/static/app.js",
]

ui_files = {
    file: (root / file).is_file()
    for file in required_ui
}

try:
    sdk_version = version("sie-sdk")
except Exception:
    sdk_version = None

report = {
    "project": "AXIOM",
    "version": "0.1.0",
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "python_version": platform.python_version(),
    "platform": platform.platform(),
    "sie_sdk_version": sdk_version,
    "compiled_python_files": len(compiled),
    "tests": {
        "total": result.testsRun,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "successful": result.wasSuccessful(),
    },
    "docker": docker,
    "sandbox_image": image,
    "ui_files": ui_files,
    "verified_repair_reports": verified,
    "experiment_reports": reports,
    "live_inference_enabled": False,
    "new_inference_calls": 0,
    "additional_inference_cost_usd": 0,
}

ready = (
    result.wasSuccessful()
    and docker["returncode"] == 0
    and image["returncode"] == 0
    and all(ui_files.values())
    and bool(verified)
    and sdk_version is not None
)

report["release_validation"] = (
    "passed" if ready else "failed"
)

output = destination / f"RELEASE_VALIDATION_{stamp}.json"

output.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8",
)

print("\n=== RELEASE VALIDATION SUMMARY ===")
print(json.dumps({
    "tests": report["tests"],
    "compiled_python_files": len(compiled),
    "docker_available": docker["returncode"] == 0,
    "sandbox_image_available": image["returncode"] == 0,
    "ui_files_present": all(ui_files.values()),
    "verified_repair_reports": len(verified),
    "experiment_reports": len(reports),
    "release_validation": report["release_validation"],
    "additional_inference_cost_usd": 0,
}, indent=2))

print("\nReport saved:", output)

sys.exit(0 if ready else 1)
