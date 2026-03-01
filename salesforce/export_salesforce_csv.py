from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from config_loader import load_config  # noqa: E402


LEAD_COLUMNS = [
    "LastName",
    "Company",
    "Street",
    "City",
    "State",
    "PostalCode",
    "Phone",
    "LeadSource",
    "Status",
    "Description",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Salesforce Lead import CSV files")
    parser.add_argument(
        "--config",
        default=None,
        help="Optional override TOML config path (absolute or relative to project root)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(ROOT, args.config)

    processed_dir = ROOT / cfg["paths"]["processed_dir"]
    input_path = processed_dir / "or_outreach_shortlist.csv"
    output_path = ROOT / cfg["salesforce_files"]["lead_csv"]
    safe_output_path = ROOT / cfg["salesforce_files"]["safe_lead_csv"]

    if not input_path.exists():
        raise FileNotFoundError(
            "Run src/build_pipeline.py first so data/processed/or_outreach_shortlist.csv exists."
        )

    df = pd.read_csv(input_path)
    if "LastName" not in df.columns:
        df["LastName"] = "Referral Partner"
    missing = [col for col in LEAD_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns for Salesforce Lead import: {missing}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    lead_df = df[LEAD_COLUMNS].copy()
    lead_df.to_csv(output_path, index=False)

    safe_cols = ["LastName", "Company", "City", "State", "Description"]
    lead_df[safe_cols].to_csv(safe_output_path, index=False)

    print(f"Wrote Salesforce Lead import file: {output_path}")
    print(f"Wrote Salesforce safe import file: {safe_output_path}")
    print("Upload in Salesforce Developer Edition: Setup -> Data Import Wizard -> Leads")


if __name__ == "__main__":
    main()
