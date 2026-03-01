from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from config_loader import load_config


ROOT = Path(__file__).resolve().parents[1]


@dataclass
class CheckResult:
    name: str
    status: str
    details: str


def _required_columns_check(df: pd.DataFrame, required: list[str], name: str) -> CheckResult:
    missing = [col for col in required if col not in df.columns]
    if missing:
        return CheckResult(name=name, status="fail", details=f"Missing columns: {missing}")
    return CheckResult(name=name, status="pass", details="All required columns present")


def _row_count_check(df: pd.DataFrame, minimum: int, name: str) -> CheckResult:
    count = len(df)
    if count < minimum:
        return CheckResult(name=name, status="fail", details=f"Row count {count} < minimum {minimum}")
    return CheckResult(name=name, status="pass", details=f"Row count {count}")


def _null_check(df: pd.DataFrame, columns: list[str], name: str) -> CheckResult:
    null_counts = df[columns].isna().sum().to_dict()
    non_zero = {k: int(v) for k, v in null_counts.items() if int(v) > 0}
    if non_zero:
        return CheckResult(name=name, status="fail", details=f"Null values found: {non_zero}")
    return CheckResult(name=name, status="pass", details="No nulls in required columns")


def _latest_month_freshness(df: pd.DataFrame, month_col: str, max_age_months: int, name: str) -> CheckResult:
    latest = pd.to_datetime(df[month_col], format="%Y-%m", errors="coerce").max()
    if pd.isna(latest):
        return CheckResult(name=name, status="fail", details="Could not parse latest month")

    now = pd.Timestamp.now(tz=timezone.utc)
    age_months = (now.year - latest.year) * 12 + (now.month - latest.month)
    if age_months > max_age_months:
        return CheckResult(
            name=name,
            status="fail",
            details=f"Latest month {latest.strftime('%Y-%m')} is {age_months} months old (> {max_age_months})",
        )
    return CheckResult(
        name=name,
        status="pass",
        details=f"Latest month {latest.strftime('%Y-%m')} within {age_months} months",
    )


def validate_outputs(cfg: dict[str, Any]) -> dict[str, Any]:
    paths = cfg["paths"]
    dq = cfg["data_quality"]
    processed_dir = ROOT / paths["processed_dir"]

    facilities = pd.read_csv(processed_dir / "facilities_clean.csv")
    state_summary = pd.read_csv(processed_dir / "state_summary.csv")
    shortlist = pd.read_csv(processed_dir / "or_outreach_shortlist.csv")
    cdc_or = pd.read_csv(processed_dir / "cdc_or_monthly_overdose_deaths.csv")
    cdc_us = pd.read_csv(processed_dir / "cdc_us_monthly_overdose_deaths.csv")

    checks: list[CheckResult] = []

    checks.append(
        _required_columns_check(
            facilities,
            dq["facilities_required_columns"],
            "facilities_required_columns",
        )
    )
    checks.append(_row_count_check(facilities, int(dq["facilities_min_rows"]), "facilities_min_rows"))
    checks.append(_null_check(facilities, ["name1", "state"], "facilities_key_nulls"))

    checks.append(
        _required_columns_check(
            state_summary,
            dq["state_summary_required_columns"],
            "state_summary_required_columns",
        )
    )
    checks.append(_row_count_check(state_summary, int(dq["state_summary_min_rows"]), "state_summary_min_rows"))

    checks.append(
        _required_columns_check(
            shortlist,
            dq["shortlist_required_columns"],
            "shortlist_required_columns",
        )
    )
    checks.append(_row_count_check(shortlist, int(dq["shortlist_min_rows"]), "shortlist_non_empty"))

    if {"Company", "Street", "City"}.issubset(shortlist.columns):
        duplicate_count = int(shortlist.duplicated(subset=["Company", "Street", "City"]).sum())
        if duplicate_count > 0:
            checks.append(
                CheckResult(
                    name="shortlist_duplicates",
                    status="warn",
                    details=f"Found {duplicate_count} duplicate rows by Company+Street+City",
                )
            )
        else:
            checks.append(
                CheckResult(name="shortlist_duplicates", status="pass", details="No duplicate facility rows")
            )

    max_age = int(dq["cdc_freshness_max_age_months"])
    checks.append(_latest_month_freshness(cdc_or, "year_month", max_age, "cdc_or_freshness"))
    checks.append(_latest_month_freshness(cdc_us, "year_month", max_age, "cdc_us_freshness"))

    failures = [c for c in checks if c.status == "fail"]
    warnings = [c for c in checks if c.status == "warn"]

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "fail" if failures else "pass",
        "failure_count": len(failures),
        "warning_count": len(warnings),
        "checks": [c.__dict__ for c in checks],
        "metrics": {
            "facilities_rows": int(len(facilities)),
            "states_rows": int(len(state_summary)),
            "shortlist_rows": int(len(shortlist)),
            "cdc_or_latest_month": str(cdc_or["year_month"].iloc[-1]),
            "cdc_us_latest_month": str(cdc_us["year_month"].iloc[-1]),
        },
    }
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run production data quality checks")
    parser.add_argument(
        "--output",
        default=str(ROOT / "outputs/data_quality_report.json"),
        help="Where to write JSON report",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Optional override TOML config path (absolute or relative to project root)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(ROOT, args.config)

    report = validate_outputs(cfg)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Wrote data quality report: {output_path}")
    print(f"Status: {report['status']} (failures={report['failure_count']}, warnings={report['warning_count']})")

    if report["status"] == "fail":
        raise SystemExit("Data quality checks failed")


if __name__ == "__main__":
    main()
