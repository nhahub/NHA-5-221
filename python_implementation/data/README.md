# Data folder

No dataset files are committed to this repository.

| Folder | Content |
|---|---|
| `raw/` | Optional location for the original CSV. Raw data is never modified by any script. |
| `interim/` | Intermediate outputs produced by the pipeline. |
| `processed/` | `us_accidents_clean.parquet`, produced by `python -m us_accidents.cli clean` from the raw CSV. `processed/sample/` holds sample-mode output. |

## Source

- Dataset: US Accidents (2016-2023), Sobhan Moosavi
- Kaggle: https://www.kaggle.com/datasets/sobhanmoosavi/us-accidents/data
- File used: `US_Accidents_March23.csv` (about 3.6 GB)

## Local raw file location

The raw CSV is referenced through `US_ACCIDENTS_RAW_CSV` in `.env`. It does not have to be moved into `data/raw/`.

## Rules

- Raw files are read-only inputs.
- Every generated file is reproducible from code and configuration.
- Only compact reports from `reports/data_quality/` are shared outside the PC.
