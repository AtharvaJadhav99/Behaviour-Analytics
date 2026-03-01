from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS_DIR = ROOT / "outputs"
RUNS_DIR = OUTPUTS_DIR / "runs"


def run_step(name: str, command: list[str]) -> dict:
    start = time.time()
    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    duration = round(time.time() - start, 3)
    return {
        "name": name,
        "command": command,
        "exit_code": int(result.returncode),
        "duration_seconds": duration,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Production-style runner for behavioral health analytics project")
    parser.add_argument(
        "--config",
        default=None,
        help="Optional override TOML config path (absolute or relative to project root)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    config_args = ["--config", args.config] if args.config else []

    steps = [
        ("build_pipeline", [sys.executable, str(ROOT / "src/build_pipeline.py"), *config_args]),
        ("export_salesforce_csv", [sys.executable, str(ROOT / "salesforce/export_salesforce_csv.py"), *config_args]),
        (
            "data_quality",
            [
                sys.executable,
                str(ROOT / "src/data_quality.py"),
                "--output",
                str(run_dir / "data_quality_report.json"),
                *config_args,
            ],
        ),
    ]

    records = []
    overall_status = "pass"

    for name, cmd in steps:
        result = run_step(name, cmd)
        records.append(result)

        write_text(run_dir / f"{name}.stdout.log", result["stdout"])
        write_text(run_dir / f"{name}.stderr.log", result["stderr"])

        if result["exit_code"] != 0:
            overall_status = "fail"
            break

    summary = {
        "run_id": run_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": overall_status,
        "config_override": args.config,
        "steps": [
            {
                "name": r["name"],
                "command": r["command"],
                "exit_code": r["exit_code"],
                "duration_seconds": r["duration_seconds"],
            }
            for r in records
        ],
    }

    write_text(run_dir / "run_manifest.json", json.dumps(summary, indent=2))
    write_text(OUTPUTS_DIR / "latest_run_id.txt", run_id + "\n")

    print(f"Run ID: {run_id}")
    print(f"Run status: {overall_status}")
    print(f"Run artifacts: {run_dir}")

    if overall_status != "pass":
        failed = next((r for r in records if r["exit_code"] != 0), None)
        if failed:
            print(f"Failed step: {failed['name']}")
            print("--- stderr ---")
            print(failed["stderr"].strip() or "(empty)")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
