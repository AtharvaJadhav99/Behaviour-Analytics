from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from config_loader import load_config


ROOT = Path(__file__).resolve().parents[1]


def parse_codes(raw_text: str, valid_codes: set[str]) -> set[str]:
    if pd.isna(raw_text):
        return set()
    tokens = re.findall(r"[A-Z0-9]+", str(raw_text).upper())
    return {token for token in tokens if token in valid_codes}


def as_percent(series: pd.Series) -> pd.Series:
    return (series * 100.0).round(1)


def load_cdc_trend(path: Path) -> pd.DataFrame:
    trend = pd.read_csv(path)
    trend["data_value"] = pd.to_numeric(trend["data_value"], errors="coerce")
    trend = trend.dropna(subset=["data_value"]).copy()
    trend["date"] = pd.to_datetime(
        trend["year"].astype(str) + "-" + trend["month"].astype(str),
        format="%Y-%B",
        errors="coerce",
    )
    trend = trend.dropna(subset=["date"]).sort_values("date")
    trend["data_value"] = trend["data_value"].round(0).astype(int)
    trend["year_month"] = trend["date"].dt.strftime("%Y-%m")
    return trend


def _paths(cfg: dict[str, Any]) -> dict[str, Path]:
    p = cfg["paths"]
    raw_dir = ROOT / p["raw_dir"]
    processed_dir = ROOT / p["processed_dir"]
    outputs_dir = ROOT / p["outputs_dir"]
    return {
        "raw_dir": raw_dir,
        "processed_dir": processed_dir,
        "outputs_dir": outputs_dir,
        "raw_xlsx": raw_dir / p["samhsa_file"],
        "raw_outcomes": raw_dir / p["outcomes_file"],
        "raw_cdc_or": raw_dir / p["cdc_or_file"],
        "raw_cdc_us": raw_dir / p["cdc_us_file"],
        "db_path": outputs_dir / p["db_file"],
    }


def load_and_transform(cfg: dict[str, Any], paths: dict[str, Path]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    facilities = pd.read_excel(paths["raw_xlsx"], sheet_name="Facilities List")
    service_ref = pd.read_excel(paths["raw_xlsx"], sheet_name="Service Code Reference")

    facilities = facilities.fillna("")
    facilities["state"] = facilities["state"].astype(str).str.strip().str.upper()
    facilities["zip"] = facilities["zip"].astype(str).str.extract(r"(\d{5})", expand=False).fillna("")

    exclude_patterns: list[str] = cfg.get("facility_filters", {}).get("exclude_name_patterns", [])
    for pattern in exclude_patterns:
        facilities = facilities[
            ~facilities["name1"].astype(str).str.contains(pattern, case=False, na=False)
        ]
    facilities = facilities.copy()

    valid_codes = set(service_ref["service_code"].dropna().astype(str).str.strip().str.upper())

    facilities["service_codes"] = facilities["service_code_info"].map(lambda value: sorted(parse_codes(value, valid_codes)))
    facilities["service_code_count"] = facilities["service_codes"].map(len)

    features: dict[str, list[str]] = cfg["features"]
    for flag, codes in features.items():
        codes_set = set(codes)
        facilities[flag] = facilities["service_codes"].map(lambda found: int(bool(set(found) & codes_set)))

    weights: dict[str, int] = cfg["scoring"]["weights"]
    facilities["priority_score"] = 0
    for flag, weight in weights.items():
        facilities["priority_score"] = facilities["priority_score"] + facilities[flag] * int(weight)

    state_summary = (
        facilities.groupby("state", as_index=False)
        .agg(
            facilities=("name1", "count"),
            avg_priority_score=("priority_score", "mean"),
            outpatient_rate=("has_outpatient", "mean"),
            residential_rate=("has_residential", "mean"),
            detox_rate=("has_detox", "mean"),
            mat_rate=("has_mat", "mean"),
            cooccurring_rate=("has_cooccurring", "mean"),
            telehealth_rate=("has_telehealth", "mean"),
        )
        .sort_values("facilities", ascending=False)
    )

    for col in [
        "outpatient_rate",
        "residential_rate",
        "detox_rate",
        "mat_rate",
        "cooccurring_rate",
        "telehealth_rate",
    ]:
        state_summary[col] = as_percent(state_summary[col])

    state_summary["avg_priority_score"] = state_summary["avg_priority_score"].round(1)

    outcomes = pd.read_csv(paths["raw_outcomes"])
    cdc_or = load_cdc_trend(paths["raw_cdc_or"])
    cdc_us = load_cdc_trend(paths["raw_cdc_us"])
    return facilities, state_summary, outcomes, cdc_or, cdc_us


def build_salesforce_shortlist(facilities: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    shortlist_cfg = cfg["shortlist"]
    subset = facilities[facilities["state"] == shortlist_cfg["state"]].copy()

    for flag in shortlist_cfg["require_flags"]:
        subset = subset[subset[flag] == 1]

    subset = subset.sort_values(
        shortlist_cfg["sort_columns"],
        ascending=shortlist_cfg["sort_ascending"],
    )

    subset = subset.drop_duplicates(subset=shortlist_cfg["dedupe_columns"], keep="first")
    subset = subset.head(int(shortlist_cfg["max_records"]))

    subset["Company"] = subset["name1"]
    subset["Street"] = subset["street1"]
    subset["City"] = subset["city"]
    subset["State"] = subset["state"]
    subset["PostalCode"] = subset["zip"]
    subset["Phone"] = subset["phone"]

    sf_defaults = cfg["salesforce_defaults"]
    subset["LeadSource"] = sf_defaults["lead_source"]
    subset["Status"] = sf_defaults["status"]
    subset["Description"] = subset.apply(
        lambda row: sf_defaults["description_template"].format(
            has_mat=row.get("has_mat", 0),
            has_cooccurring=row.get("has_cooccurring", 0),
            has_telehealth=row.get("has_telehealth", 0),
        ),
        axis=1,
    )

    return subset


def write_outputs(
    facilities: pd.DataFrame,
    state_summary: pd.DataFrame,
    outcomes: pd.DataFrame,
    cdc_or: pd.DataFrame,
    cdc_us: pd.DataFrame,
    cfg: dict[str, Any],
    paths: dict[str, Path],
) -> None:
    processed_dir = paths["processed_dir"]
    outputs_dir = paths["outputs_dir"]
    db_path = paths["db_path"]

    processed_dir.mkdir(parents=True, exist_ok=True)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    facilities_for_csv = facilities.copy()
    facilities_for_csv["service_codes"] = facilities_for_csv["service_codes"].map(lambda values: "|".join(values))

    facilities_for_csv.to_csv(processed_dir / "facilities_clean.csv", index=False)
    state_summary.to_csv(processed_dir / "state_summary.csv", index=False)
    outcomes.to_csv(processed_dir / "public_outcomes_2020_2023.csv", index=False)
    cdc_or.to_csv(processed_dir / "cdc_or_monthly_overdose_deaths.csv", index=False)
    cdc_us.to_csv(processed_dir / "cdc_us_monthly_overdose_deaths.csv", index=False)

    shortlist = build_salesforce_shortlist(facilities, cfg)
    shortlist.to_csv(processed_dir / "or_outreach_shortlist.csv", index=False)

    tables = cfg["tables"]
    with sqlite3.connect(db_path) as conn:
        facilities_for_csv.to_sql(tables["facilities"], conn, if_exists="replace", index=False)
        state_summary.to_sql(tables["state_summary"], conn, if_exists="replace", index=False)
        outcomes.to_sql(tables["outcomes"], conn, if_exists="replace", index=False)
        cdc_or.to_sql(tables["cdc_or_trend"], conn, if_exists="replace", index=False)
        cdc_us.to_sql(tables["cdc_us_trend"], conn, if_exists="replace", index=False)

    us_total = int(len(facilities))
    shortlist_state = cfg["shortlist"]["state"]
    state_count = int((facilities["state"] == shortlist_state).sum())
    us_mat = round(float((facilities["has_mat"].mean() * 100)), 1)
    state_mat = round(float((facilities[facilities["state"] == shortlist_state]["has_mat"].mean() * 100)), 1)
    latest_or = int(cdc_or.iloc[-1]["data_value"])
    latest_us = int(cdc_us.iloc[-1]["data_value"])

    dash_cfg = cfg["dashboard"]
    top_states = state_summary.head(int(dash_cfg["top_states_limit"]))[["state", "facilities", "mat_rate", "cooccurring_rate"]].to_dict(orient="records")

    dashboard_payload = {
        "cards": [
            {"label": "US SUD Facilities", "value": f"{us_total:,}"},
            {"label": f"{shortlist_state} Facilities", "value": f"{state_count:,}"},
            {"label": "US MAT Coverage", "value": f"{us_mat}%"},
            {"label": f"{shortlist_state} MAT Coverage", "value": f"{state_mat}%"},
            {"label": f"{shortlist_state} Salesforce Shortlist", "value": f"{len(shortlist):,}"},
            {"label": "Latest OR Overdose Deaths", "value": f"{latest_or:,}"},
            {"label": "Latest US Overdose Deaths", "value": f"{latest_us:,}"},
        ],
        "top_states": top_states,
        "public_outcomes": outcomes.sort_values("year").to_dict(orient="records"),
        "oregon_overdose_trend": cdc_or.tail(int(dash_cfg["overdose_trend_months"]))[["year_month", "data_value"]].to_dict(orient="records"),
        "us_overdose_trend": cdc_us.tail(int(dash_cfg["overdose_trend_months"]))[["year_month", "data_value"]].to_dict(orient="records"),
    }

    (outputs_dir / "dashboard_data.json").write_text(json.dumps(dashboard_payload, indent=2), encoding="utf-8")

    report = f"""# Behavioral Health Public Analytics Brief

## Data Sources
- SAMHSA National Directory of Drug and Alcohol Use Treatment Facilities (2024)
- CDC Provisional Drug Overdose Death Counts (monthly, 12-month ending)
- Public outcome-study metrics (2020, 2021, 2023)

## Headline Metrics
- Total U.S. facilities in SAMHSA extract: **{us_total:,}**
- {shortlist_state} facilities in SAMHSA extract: **{state_count:,}**
- U.S. facilities offering MAT-related services: **{us_mat}%**
- {shortlist_state} facilities offering MAT-related services: **{state_mat}%**
- Salesforce-ready {shortlist_state} outreach shortlist size: **{len(shortlist):,}**
- Latest Oregon 12-month ending overdose deaths (CDC): **{latest_or:,}**
- Latest U.S. 12-month ending overdose deaths (CDC): **{latest_us:,}**

## Why This Matches a Behavioral Health Data Analyst JD
- Produces reusable data collection + transformation pipeline
- Uses SQL-ready tables and reporting payloads for tools like Power BI/Tableau
- Supports operational decisions (market coverage, referral-network opportunities)
- Includes executive-facing outcomes context and trend-ready outputs
"""

    (outputs_dir / "executive_brief.md").write_text(report, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build behavioral health analytics outputs")
    parser.add_argument(
        "--config",
        default=None,
        help="Optional override TOML config path (absolute or relative to project root)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(ROOT, args.config)
    paths = _paths(cfg)

    facilities, state_summary, outcomes, cdc_or, cdc_us = load_and_transform(cfg, paths)
    write_outputs(facilities, state_summary, outcomes, cdc_or, cdc_us, cfg, paths)

    print("Built pipeline outputs:")
    print(f"- {paths['processed_dir'] / 'facilities_clean.csv'}")
    print(f"- {paths['processed_dir'] / 'state_summary.csv'}")
    print(f"- {paths['processed_dir'] / 'or_outreach_shortlist.csv'}")
    print(f"- {paths['processed_dir'] / 'cdc_or_monthly_overdose_deaths.csv'}")
    print(f"- {paths['processed_dir'] / 'cdc_us_monthly_overdose_deaths.csv'}")
    print(f"- {paths['db_path']}")
    print(f"- {paths['outputs_dir'] / 'executive_brief.md'}")
    print(f"- {paths['outputs_dir'] / 'dashboard_data.json'}")


if __name__ == "__main__":
    main()
