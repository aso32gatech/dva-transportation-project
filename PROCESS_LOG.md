# Project Process Log

Chronological record of data-processing steps. **Analysis how-to:** see `README_PIPELINE.md`.

## Current repo layout (scripts)

These are the active scripts under `scripts/`:

| Script | Role |
|--------|------|
| `build_zip_base.py` | Step 1: merge population + transport → `zip_base.csv` (from `dva.sqlite` **or** `--pop-csv` + `--transport-csv`) |
| `prepare_zip_model_features.py` | Step 2: need features → `zip_model_features.csv` |
| `run_hdbscan_zip_clusters.py` | Step 3: HDBSCAN on need features |
| `build_zip_efficiency_access_from_stops.py` | Step 4: stop→ZCTA allocation + NTD metrics → `zip_efficiency_access_features.csv` |
| `build_zip_need_efficiency_table.py` | Step 5: merge + need×efficiency matrix (2×2 or 3×3; tunable scope & efficiency scaling) |
| `export_zip_quadrant_and_scores.py` | Step 6: map-ready CSV + good/bad summary |
| `run_all_pipeline.py` | One command: steps 1–6. Use `--from-csv` for Step 1 from Census CSVs only. |

**Removed (no longer in repo):** `run_all_pipeline_singlefile.py`, `export_zcta_quadrant_geojson.py`, `export_zcta_quadrant_compact.py`. Large map layers (`*.geojson`, `*.gpkg`) may still exist under `data/processed/` from earlier runs; mapping is done in **QGIS** by joining `zip_quadrant_for_map.csv` to `ZIP Shape Files/tl_2020_us_zcta520.shp`.

---

## Step 1 (done): National ZIP base

- **Ran:** `scripts/build_zip_base.py` (default: tables from `dva.sqlite`; optional: `--pop-csv` / `--transport-csv`).
- **Out:** `data/processed/zip_base.csv`
- **Notes:** `zcta5` from `860Z200US` / `8600000US` GEO_ID patterns; outer merge; drop `GEO_ID = 'Geography'` row.

## Step 2 (done): Need features

- **Ran:** `prepare_zip_model_features.py`
- **Out:** `data/processed/zip_model_features.csv`
- **Notes:** `public_transit_share_workers`, etc.

## Step 3 (done): HDBSCAN (need-side)

- **Ran:** `run_hdbscan_zip_clusters.py`
- **Out:** `zip_clusters.csv`, `zip_cluster_summary.csv`
- **Notes:** Optional tuning runs produced `zip_clusters_mcs20_ms5.csv` / `zip_cluster_summary_mcs20_ms5.csv` (may still be on disk).

## Step 4 (done): Efficiency/access proxy (stop-based → ZIP)

- **Ran:** `build_zip_efficiency_access_from_stops.py` (full run; smoke test used `--debug-n 10000`).
- **Out:** `data/processed/zip_efficiency_access_features.csv`
- **Notes:** Stops from `dva.sqlite` → point-in-polygon to ZCTA (`tl_2020_us_zcta520.shp`); NTD metrics allocated by stop-share weights. Route-line geometry not in SQLite; proxy is stop-based.

## Step 5 (done): Merge + need × efficiency matrix

- **Ran:** `build_zip_need_efficiency_table.py` (defaults: 3 tiers per axis, national tertiles among non-zero; flags: `--matrix-tiers`, `--scope`, `--efficiency-mode`).
- **Out:** `zip_need_efficiency_table.csv`, `zip_quadrant_summary.csv`
- **Notes:** Zeros → Low on that axis. Among positives: **3 tiers** = tertiles (⅓, ⅔); **2 tiers** = top quartile for High. Optional **`pop_tertile`** scope compares ZIPs within population-size peers; optional **`per_worker`** / **`per_capita`** efficiency scaling.

## Step 6 (done): Map-ready CSV + good/bad

- **Ran:** `export_zip_quadrant_and_scores.py`
- **Out:** `zip_quadrant_for_map.csv`, `zip_good_bad_summary.csv`

## Mapping (current practice)

- **Not** automated in Python anymore (export scripts removed).
- **QGIS:** load `tl_2020_us_zcta520.shp`, join attributes from `zip_quadrant_for_map.csv` on `zcta5` / `ZCTA5CE20`, symbology on `quadrant`.

## One-command reproduction

```bash
python scripts/run_all_pipeline.py
```

Step 1 from Census CSVs (Step 4 still uses `dva.sqlite`):

```bash
python scripts/run_all_pipeline.py --from-csv
```
