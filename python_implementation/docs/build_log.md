# Build log

## Milestone 0 - Project foundation

Status: delivered. Sandbox tests passed. Local Windows verification: pending user report.

| File | Purpose |
|---|---|
| `.gitignore`, `.env.example`, `pyproject.toml`, `README.md`, `data/README.md` | Project foundation |
| `src/us_accidents/__init__.py`, `config.py` | Package and path settings loaded from `.env` |
| `src/us_accidents/cli.py` | `check` command |
| `tests/test_config.py`, `tests/test_cli.py` | Foundation tests |
| `docs/build_log.md`, `docs/next_step.md` | Progress tracking |

## Milestone 1 - Local data inventory and profiling tools

Status: delivered. Sandbox tests (synthetic fixtures) passed. Local Windows run on the real dataset: pending user execution.

| File | Purpose |
|---|---|
| `src/us_accidents/reporting.py` | Atomic JSON, CSV and Markdown writers |
| `src/us_accidents/data/schema.py` | Expected column groups and placeholder vocabulary |
| `src/us_accidents/data/sources.py` | DuckDB connection, memory limits, CSV cache and Parquet view |
| `src/us_accidents/data/inventory.py` | File description, Parquet metadata, schema comparison |
| `src/us_accidents/data/profiling.py` | Column, severity, year, source and category profiling |
| `src/us_accidents/data/profile_report.py` | Report file writers and combined Markdown report |
| `src/us_accidents/cli.py` | Added `inventory` and `profile` commands |
| `tests/conftest.py` | Synthetic CSV and Parquet fixtures |
| `tests/test_profiling.py`, `tests/test_cli_profile.py`, `tests/test_reporting.py` | Profiling, CLI and writer tests |
| `README.md` | Updated commands and outputs |

Changed from Milestone 0: `src/us_accidents/cli.py`, `src/us_accidents/__init__.py`, `pyproject.toml` (version 0.2.0), `README.md`, `docs/build_log.md`, `docs/next_step.md`.

Test status:

- Claude sandbox, synthetic fixtures: 25 passed (3 Milestone 0 tests plus 22 Milestone 1 tests). Not a full-data run.
- Local Windows run on the 3.6 GB CSV: pending.

## Milestone 2 - Data-quality audit

Status: delivered. Sandbox tests (synthetic fixtures with planted defects) passed. Local Windows run on the real 3.6 GB CSV: pending user execution. No Parquet file is used; the audit runs on the raw CSV only.

| File | Purpose |
|---|---|
| `src/us_accidents/audit/checks.py` | Schema, types, duplicates, coordinates, timestamps, numeric ranges, categories, text hygiene, coverage and missingness checks |
| `src/us_accidents/audit/findings.py` | Finding rules and statuses |
| `src/us_accidents/audit/runner.py` | Audit orchestration |
| `src/us_accidents/audit/report.py` | CSV, JSON and Markdown outputs |
| `src/us_accidents/data/schema.py` | Added expected raw columns, review thresholds and audit settings |
| `src/us_accidents/data/sources.py` | Added reusable DuckDB cache (`--keep-cache`) |
| `src/us_accidents/cli.py` | Added `audit` and `clear-cache` commands, `--keep-cache` for `profile` |
| `tests/test_audit.py`, `tests/conftest.py` | Audit tests and defect fixture |
| `docs/data_quality_report.md` | Audit method, statuses, thresholds |
| `README.md` | Updated commands and outputs |

Test status:

- Claude sandbox, synthetic fixtures: 38 passed (all milestones). Not a full-data run.
- Local Windows run on the 3.6 GB CSV: pending.

## Milestone 3 - Reproducible cleaning and feature engineering

Status: delivered. Sandbox tests (synthetic fixtures with planted defects) passed. Local Windows run on the real 3.6 GB CSV: pending user execution. No Parquet file is used as input; the processed Parquet is produced from the raw CSV.

| File | Purpose |
|---|---|
| `src/us_accidents/cleaning/rules.py` | Filters, hard bounds, wind and weather mappings, bucket rules |
| `src/us_accidents/cleaning/expressions.py` | SQL for typing, normalization, derived features and correction counting |
| `src/us_accidents/cleaning/stages.py` | Typed table, duplicate tables, row decisions, row accounting, Parquet writer |
| `src/us_accidents/cleaning/validation.py` | Independent checks on the output file and summary tables |
| `src/us_accidents/cleaning/runner.py` | Pipeline orchestration |
| `src/us_accidents/cleaning/report.py` | CSV, JSON and Markdown outputs |
| `src/us_accidents/cli.py` | Added `clean` command |
| `src/us_accidents/config.py` | Added `cleaning_dir` |
| `tests/test_cleaning.py`, `tests/conftest.py` | Cleaning tests and defect fixture |
| `docs/cleaning_decisions.md` | Every rule, bound, definition and validation check |
| `README.md`, `data/README.md`, `.gitignore`, `pyproject.toml` | Updated commands, outputs, ignore rules, version 0.4.0 |

Test status:

- Claude sandbox, synthetic fixtures: 68 passed (38 from Milestones 0-2 plus 30 Milestone 3 tests). A 300,000-row synthetic CSV also completed with all validation checks passing. Not a full-data run.
- Local Windows run on the 3.6 GB CSV: pending.

### Milestone 3 local verification and update

Local Windows results reported by the user (Python 3.14.0, DuckDB 2.0.1): 68 tests passed; audit and clean ran on the full 7,728,394-row CSV; cleaning validation 21 passed, 0 failed; 0 rows removed; processed Parquet written (57.4 s).

Update after reviewing the real cleaning report: `Weather_Condition` value `N/A Precipitation` (3,252 rows) was bucketed as Rain by the keyword rules. It is now treated as unavailable (null, bucket `Unavailable`). Changed: `cleaning/rules.py`, `cleaning/expressions.py`, `cleaning/validation.py`, `tests/conftest.py`, `tests/test_cleaning.py`, `docs/cleaning_decisions.md`. Sandbox tests: 69 passed. Rerun `clean` to regenerate the Parquet.

## Milestone 4 - Exploratory data analysis

Status: delivered. Sandbox tests (synthetic fixtures) passed. Local Windows run on the full processed Parquet: pending user execution. Input is `data/processed/us_accidents_clean.parquet` produced by Milestone 3 from the raw CSV; no external Parquet file is used.

| File | Purpose |
|---|---|
| `src/us_accidents/eda/queries.py` | All aggregate SQL (42 tables), bands, histogram specs, required columns |
| `src/us_accidents/eda/relationships.py` | Bias-corrected Cramer's V and Pearson correlation tables |
| `src/us_accidents/eda/insights.py` | 21 insight builders; each statement is computed from result tables |
| `src/us_accidents/eda/figures.py` | 25 matplotlib figures with a colour-blind-safe palette and a figure index |
| `src/us_accidents/eda/runner.py` | DuckDB connection over the Parquet, column check, orchestration |
| `src/us_accidents/eda/report.py` | CSV tables, Markdown report, insights, summary JSON |
| `src/us_accidents/cli.py`, `config.py` | Added `eda` command and `eda_dir`; `matplotlib` added to the package check |
| `notebooks/04_exploratory_data_analysis.ipynb` | Viewer notebook for the generated outputs |
| `tests/test_eda.py`, `tests/eda_data.py` | 25 tests on a 6,000-row synthetic raw CSV that is cleaned and analysed end to end |
| `docs/eda_findings.md` | Method, topic coverage, interpretation rules |
| `README.md`, `.gitignore`, `pyproject.toml` | Updated commands, ignore rules, version 0.5.0, matplotlib dependency |

Test status:

- Claude sandbox, synthetic fixtures: 94 passed (69 from Milestones 0-3 plus 25 Milestone 4 tests). Not a full-data run.
- Local Windows run on the 7.7 million row processed file: pending.

## Milestone 5 - ML dataset and feature policy (2026-12-04)

Delivered
- New package src/us_accidents/ml: feature_policy, leakage, settings, progress, dataset, coverage, association, validation, report and a command entry point (python -m us_accidents.ml).
- Policy that classifies all 82 cleaned columns, five feature sets and a leakage guard.
- Chronological split: train before 2021-01-01, validation 2021, test from 2022-01-01. Cutoffs are options.
- ML dataset file data/processed/ml/ml_dataset.parquet and reports in reports/ml_dataset.
- Source and year proxy screen, class coverage by split, source and year, candidate cutoff comparison, unseen category rates, and 18 build checks.
- docs/ml_feature_policy.md and docs/eda_findings_confirmed.md.
- tests/test_ml_dataset.py with 49 tests.

Findings from the Milestone 4 review that shaped the policy
- Class 4 is 93.0 percent Source1 and class 3 is 85.2 percent Source2.
- Source1 has no class 3 records from 2021 onward.
- End coordinates are missing for all of Source2 and Source3.
- The share of classes 3 and 4 falls from 35.65 percent in 2018 to 2.86 percent in 2023.

Decisions
- Source, Year, End_Time, Duration_min, Distance(mi), End_Lat, End_Lng, End_Coordinates_Missing, Street, Zipcode and Airport_Code are not model features.
- Rows flagged as same-event duplicates stay in all splits. Evaluation is reported with and without them.
- No existing project file was edited. The milestone adds new files only.

Test status
- Claude sandbox, synthetic data: 49 new tests passed. The combined suite was not run there because the earlier project files were not available.
- Full 1,000,000-row synthetic run of the command with a 2 GiB memory limit: finished without errors in about 5 seconds.
- User PC with the real data: pending.


## Milestone 6: preprocessing and model comparison

- Added `src/us_accidents/training/`, `tests/test_model_training.py`, `requirements-training.txt` and `docs/model_training.md`.
- Ten experiments including a majority baseline and a source ablation.
- Verified in the Claude sandbox on synthetic data only. Local full run pending.


## Milestone 7: evaluation and model card

- Added `src/us_accidents/evaluation/`, `tests/test_model_evaluation.py`, `docs/model_evaluation.md` and `docs/model_comparison_results.md`.
- Updated `tests/test_model_training.py` to share its synthetic project builder.
- Verified in the Claude sandbox on synthetic data only. Local run pending.


## Milestone 8: FastAPI service

- Added `src/us_accidents/api/`, `tests/test_api.py`, `requirements-api.txt`, `docs/api.md` and `examples/predict_request.json`.
- Verified in the Claude sandbox on synthetic data only. Local run pending.


## Milestone 9 - n8n chatbot

- Added `docker-compose.n8n.yml`, `.env.n8n.example`.
- Added `n8n/workflows/us_accidents_chatbot.json` (Chat Trigger, AI Agent, Groq model, window memory, 5 HTTP tools).
- Added `docs/n8n_setup.md`, `docs/chatbot_design.md`, `scripts/test_chatbot.ps1`, `tests/test_n8n_workflow.py`.
- Sandbox: 15 workflow structure checks passed (static JSON checks, no live n8n).
- Your PC: pending (import, Groq credential, live chat test).


## Milestone 9 - n8n chatbot

- Added `docker-compose.n8n.yml`, `.env.n8n.example`.
- Added `n8n/workflows/us_accidents_chatbot.json` (Chat Trigger, AI Agent, Groq model, window memory, 5 HTTP tools).
- Added `docs/n8n_setup.md`, `docs/chatbot_design.md`, `scripts/test_chatbot.ps1`, `tests/test_n8n_workflow.py`.
- Sandbox: 15 workflow structure checks passed (static JSON checks, no live n8n).
- Your PC: pending (import, Groq credential, live chat test).


## Milestone 9 - n8n chatbot

- Added `docker-compose.n8n.yml`, `.env.n8n.example`.
- Added `n8n/workflows/us_accidents_chatbot.json` (Chat Trigger, AI Agent, Groq model, window memory, 5 HTTP tools).
- Added `docs/n8n_setup.md`, `docs/chatbot_design.md`, `scripts/test_chatbot.ps1`, `tests/test_n8n_workflow.py`.
- Sandbox: 15 workflow structure checks passed (static JSON checks, no live n8n).
- Your PC: pending (import, Groq credential, live chat test).


## Milestone 10 update: Supabase-style website theme

- Replaced `website/frontend/src/styles.css` with a dark design system modelled on the Supabase Studio project home page.
- New app shell: header with breadcrumb and live API health pill, icon rail navigation, mobile tab navigation.
- KPI cards became status tiles with icons (`lucide-react` added to `package.json`).
- Cards have a bordered header and body. Bar charts have a column hover overlay.
- Added `fetchHealth` to the API client with a unit test (23 tests).
- Fixed the skip link, which previously changed the page hash to `#main` and switched to the Dashboard.
- Added `docs/frontend_style.md`.

