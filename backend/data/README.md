# Data

## `raw/ai4i2020.csv` — AI4I 2020 Predictive Maintenance Dataset

- **Source:** Stephan Matzka, *AI4I 2020 Predictive Maintenance Dataset*, UCI Machine Learning Repository
  (dataset 601, <https://archive.ics.uci.edu/dataset/601>). Licensed **CC BY 4.0**, so attribution is required when redistributing.
- **What it is:** 10,000 rows of **synthetic** milling-process data. Each row has the product quality variant (L/M/H),
  air and process temperature, rotational speed, torque and tool wear, plus a machine-failure flag and five failure-mode flags
  (TWF, HDF, PWF, OSF, RNF).
- **How this copy was obtained:** the UCI download was blocked by the development environment's network policy, so
  the file was **reconstructed** from a public GitHub mirror that splits the dataset into three files.
  It was then checked against the dataset's published statistics: 10,000 rows, 339 failures, failure modes
  TWF 46 / HDF 115 / PWF 95 / OSF 98 / RNF 19, and product types L 6,000 / M 2,997 / H 1,003. All match.
  This is a count-level check, not a byte-for-byte comparison with the UCI original. If you can reach UCI, you can replace the file
  with the official download (same column names); the loader accepts the original headers.
- **Used for:** training and evaluating the failure-risk classifier only. It is not used as operational data.

## Operational demo data

None of it is stored here. `python -m scripts.seed` generates it deterministically (seed 42) into PostgreSQL:
12 machines on 3 lines, 3 shifts per day, 2026-06-01 → 2026-11-30, with scripted degradation episodes.
See `app/data_generation/` and `docs/ML_METHODOLOGY.md`.
