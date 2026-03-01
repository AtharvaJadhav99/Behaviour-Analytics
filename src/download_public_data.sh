#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RAW_DIR="$ROOT_DIR/data/raw"
mkdir -p "$RAW_DIR"

curl -L 'https://www.samhsa.gov/data/sites/default/files/reports/rpt53015/National%20Directory%20SU%202024_Final.xlsx' \
  -o "$RAW_DIR/samhsa_national_directory_su_2024.xlsx"

curl -L 'https://data.cdc.gov/resource/xkb8-kh2a.csv?$select=state,state_name,year,month,indicator,data_value,predicted_value&$where=state=%27OR%27%20AND%20indicator=%27Number%20of%20Drug%20Overdose%20Deaths%27%20AND%20period=%2712%20month-ending%27&$order=year,month' \
  -o "$RAW_DIR/cdc_or_monthly_overdose_deaths.csv"

curl -L 'https://data.cdc.gov/resource/xkb8-kh2a.csv?$select=state,state_name,year,month,indicator,data_value,predicted_value&$where=state=%27US%27%20AND%20indicator=%27Number%20of%20Drug%20Overdose%20Deaths%27%20AND%20period=%2712%20month-ending%27&$limit=5000&$order=year,month' \
  -o "$RAW_DIR/cdc_us_monthly_overdose_deaths.csv"

cat > "$RAW_DIR/public_outcomes_2020_2023.csv" <<'CSV'
year,population,respondents,no_relapse_pct,would_refer_pct,sobriety_rate_pct
2020,278,27,63,81,78
2021,1537,138,69,80,84
2023,1788,94,62,81,80
CSV

echo "Downloaded public datasets into $RAW_DIR"
