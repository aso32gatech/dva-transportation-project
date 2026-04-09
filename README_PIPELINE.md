# ZIP-level data pipeline

## Before you run (prerequisites)

- **Working directory:** run commands from the **project root** (the folder that contains `scripts/`, `dva.sqlite`, and `data/`).
- **Default full pipeline** needs:
  - `dva.sqlite` in the project root (ACS tables + NTM stops + NTD tables for Step 4).
  - `ZIP Shape Files/tl_2020_us_zcta520.shp` **and** its sidecars (`.shx`, `.dbf`, `.prj`, etc.) for Step 4 spatial join.
- **Python packages:** `pip install -r requirements.txt` (`pandas`, `scikit-learn`, `hdbscan`, `geopandas`).
- **Optional:** `run_all_pipeline.py --from-csv` uses the Census CSV folders for Step 1 only; Step 4 still needs `dva.sqlite` unless you change that script.

## Step 1: National ZCTA base (population + vehicles available)

This merges ACS/Census population + transport tables on a normalized **`zcta5`** key (5-digit string, leading zeros preserved). You can load from **`dva.sqlite`** or from the original **Census CSV exports** (smaller submission than shipping the whole database).

| Source table | GEO_ID pattern | Example |
|--------------|----------------|---------|
| `Population_by_ZIP` | `860Z200US` + 5 digits | `860Z200US00601` → `00601` |
| `Transport_by_Vehicles_Available` | `8600000US` + 5 digits | `8600000US00601` → `00601` |

### Setup

```bash
cd "/path/to/project"
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Run (from `dva.sqlite`)

```bash
python scripts/build_zip_base.py
```

### Run (from CSV files — no `dva.sqlite` needed for this step)

Use the same columns as the SQLite tables (`GEO_ID`, `NAME`, …):

```bash
python scripts/build_zip_base.py \
  --pop-csv "Population by ZIP/Population by ZIP.csv" \
  --transport-csv "Transport by Vehicles Available/Transport by Vehicles Available.csv"
```

**Note:** Step 4 (`build_zip_efficiency_access_from_stops.py`) still reads **NTM stops + NTD tables** from `dva.sqlite` unless you add separate CSV exports for those. To shrink the project: keep the two Census CSVs + a **small** SQLite file with only the NTM/NTD tables, or export those tables to CSV and extend Step 4 (ask if you want that).

Outputs:

- `data/processed/zip_base.csv` — one row per ZCTA; columns prefixed `pop_` and `tr_`; `source_match` shows `both`, `population_only`, or `transport_only`.

Optional: also write a SQLite table:

```bash
python scripts/build_zip_base.py --write-sqlite-table
```

## Step 2: Build modeling-ready ZIP features

Creates a compact numeric feature table focused on "need for public transportation" derived from ACS **B08141** (public transit worker counts + shares).

```bash
python scripts/prepare_zip_model_features.py
```

Outputs:

- `data/processed/zip_model_features.csv` — one row per ZCTA with numeric columns and derived shares.

### Next steps (for your analysis)

1. Add efficiency/access features by joining your `NTD*` / `NTM*` data (and allocate to ZCTAs if required).
2. Standardize/normalize features for clustering (e.g. HDBSCAN).
3. Attach ZCTA polygons from `ZIP Shape Files/` only for mapping.

---

## Reproduce everything (recommended)

To run the complete pipeline as a single entrypoint:

```bash
python scripts/run_all_pipeline.py
```

Optional HDBSCAN tuning (defaults: `--min-cluster-size 50 --min-samples 10`):

```bash
python scripts/run_all_pipeline.py --min-cluster-size 20 --min-samples 5
```

From Census CSVs for Step 1 only (Step 4 still expects `dva.sqlite` by default):

```bash
python scripts/run_all_pipeline.py --from-csv
```

### Need × efficiency matrix tuning (Step 5)

Step 5 (`build_zip_need_efficiency_table.py`) assigns each ZCTA to a **2×2** or **3×3** cell (need × efficiency).

| Flag | Meaning |
|------|--------|
| `--matrix-tiers 3` (default) | **Low / Medium / High** per axis. Cutoffs = **tertiles** (⅓ and ⅔ quantiles) among **non-zero** values. |
| `--matrix-tiers 2` | Legacy **Low / High** only (“High” = top quartile among non-zero, `--high-q` default 0.75). |
| `--efficiency-mode per_worker` (default) | Miles ÷ workers — spreads dense vs sparse areas. |
| `--efficiency-mode raw` | NTD-allocated report miles only. |
| `--efficiency-mode per_capita` | Miles ÷ population. |
| `--scope pop_tertile` (default) | ZCTAs split into **three population tiers**; tertiles computed **within each tier**. Sparse tiers fall back to national cutoffs. |
| `--scope national` | One set of cutoffs for the entire US (use if you want the older “everyone vs everyone” view). |

**Defaults** are **`pop_tertile`** + **`per_worker`** + **3 tiers** — a reasonable balance for maps that don’t paint every large city the same color.

To match the old national / raw-mile behavior:

```bash
python scripts/run_all_pipeline.py --scope national --efficiency-mode raw
```

`export_zip_quadrant_and_scores.py` still labels **Bad (underserved)** as **Low Efficiency / High Need** only.

Outputs (key):
- `data/processed/zip_need_efficiency_table.csv`
- `data/processed/zip_quadrant_for_map.csv`
- `data/processed/zip_good_bad_summary.csv`

Intermediate files are also written under `data/processed/` (e.g. `zip_base.csv`, `zip_model_features.csv`, `zip_clusters.csv`, `zip_efficiency_access_features.csv`). **Choropleth:** join `zip_quadrant_for_map.csv` to `ZIP Shape Files/tl_2020_us_zcta520.shp` in QGIS (no Python GeoJSON export script in repo).
