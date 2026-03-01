# Behavioral Health Public Analytics Project

Recruiter-ready Data Analyst project aligned to behavioral health operations: data ingestion, SQL-ready modeling, executive reporting, and Salesforce outreach activation with Aura UI.

## Data Safety
- Uses only public, organization-level datasets
- No patient-level PHI/PII and no personal contact data from individuals

## JD Alignment
- Build and maintain data collection + reporting pipeline
- Analyze clinical/operational public-health trends
- Produce SQL-ready datasets and leadership summary outputs
- Support outreach workflow via Salesforce Leads
- Present KPIs in Salesforce with an Aura component

## Data Used
1. SAMHSA directory (`data/raw/samhsa_national_directory_su_2024.xlsx`)
2. CDC overdose trends (`data/raw/cdc_or_monthly_overdose_deaths.csv`, `data/raw/cdc_us_monthly_overdose_deaths.csv`)
3. Public outcomes benchmark (`data/raw/public_outcomes_2020_2023.csv`)

Yes, the public outcomes benchmark data is used. It is loaded in `src/build_pipeline.py`, written to:
- `data/processed/public_outcomes_2020_2023.csv`
- SQL table `public_outcomes`
- leadership report context (`outputs/executive_brief.md`)

## What The Pipeline Does
1. Ingests raw files and standardizes facility records
2. Maps service codes to capability flags (MAT, co-occurring, telehealth, etc.)
3. Computes weighted `priority_score` for outreach prioritization
4. Builds state-level summary metrics
5. Builds Oregon referral shortlist for Salesforce
6. Writes processed CSVs + SQLite tables + executive brief
7. Runs quality checks (schema, row counts, freshness)

## SQL And Report Outputs
- SQL database: `outputs/behavioral_health_public_analytics.db` (generated at runtime)
- SQL tables: `facilities`, `state_summary`, `public_outcomes`, `cdc_or_overdose_trend`, `cdc_us_overdose_trend`
- Query pack: `sql/analysis_queries.sql`
- Executive brief: `outputs/executive_brief.md` (generated at runtime)
- Run manifests/logs: `outputs/runs/<run_id>/` (generated at runtime)

## Latest Local Snapshot
- Facilities analyzed: 12,200
- States/territories summarized: 54
- Oregon facilities: 187
- Oregon outreach shortlist rows: 39
- U.S. MAT coverage: 68.5%
- Oregon MAT coverage: 60.4%
- Latest CDC month in local files: 2025-09
- Public outcomes years used: 2020, 2021, 2023

## Salesforce + Aura (What We Did)
1. Generated Lead import files from shortlist:
   - `salesforce/referral_leads.csv`
   - `salesforce/referral_leads_safe.csv` (minimal fields: LastName, Company, City, State, Description)
2. Imported leads into Salesforce Developer Edition
3. Added Aura component `FacilityOutreachDashboard` to a Lightning page
4. Used Salesforce as the outreach execution layer (not just analytics storage)
5. Aura KPIs are live from Salesforce query (Apex), not hardcoded defaults

## Run
```bash
cd behavioral_health_public_analytics_project
source .venv/bin/activate
./src/download_public_data.sh
./scripts/run_prod.sh
python salesforce/export_salesforce_csv.py
```

## Config
- Main: `config/pipeline.toml`
- Override example: `config/override.example.toml`

```bash
./scripts/run_prod.sh config/override.example.toml
```

## Key Files
- Pipeline: `src/build_pipeline.py`
- Production runner: `src/run_production.py`
- Data quality: `src/data_quality.py`
- SQL: `sql/schema.sql`, `sql/analysis_queries.sql`
- Salesforce scripts: `salesforce/`
- Aura source: `force-app/main/default/aura/FacilityOutreachDashboard/`
- Apex controller: `force-app/main/default/classes/FacilityOutreachDashboardController.cls`
