#!/usr/bin/env python3
"""
Prepare numeric ZIP-level features for modeling/clustering.

Input:
  data/processed/zip_base.csv  (produced by scripts/build_zip_base.py)

Output:
  data/processed/zip_model_features.csv

This is intentionally a "small but meaningful" feature set focused on "need"
for public transportation using ACS B08141 means-of-transportation counts.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


FEATURE_COLS = {
    # Population
    "pop_population": "pop_P1_001N",
    # Total workers
    "total_workers": "tr_B08141_001E",
    # Means of transportation (counts)
    "car_drove_alone_workers": "tr_B08141_006E",
    "carpooled_workers": "tr_B08141_011E",
    "public_transit_workers": "tr_B08141_016E",
    "worked_from_home_workers": "tr_B08141_031E",
}


def as_numeric(s: pd.Series) -> pd.Series:
    # SQLite exports often become strings with blanks; coerce to numeric safely.
    return pd.to_numeric(s.replace("", pd.NA), errors="coerce")


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    in_csv = project_root / "data" / "processed" / "zip_base.csv"
    out_csv = project_root / "data" / "processed" / "zip_model_features.csv"

    df = pd.read_csv(in_csv)

    required = ["zcta5"] + list(FEATURE_COLS.values())
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing expected columns in zip_base.csv: {missing}")

    # Build a compact feature dataframe.
    feat = pd.DataFrame({"zcta5": df["zcta5"].astype(str).str.zfill(5)})
    for out_name, src_col in FEATURE_COLS.items():
        feat[out_name] = as_numeric(df[src_col])

    # Drop rows where core denominator is missing/invalid.
    feat = feat.dropna(subset=["total_workers", "public_transit_workers"])
    feat = feat[feat["total_workers"] > 0].copy()

    # Shares (need proxies).
    feat["public_transit_share_workers"] = (
        feat["public_transit_workers"] / feat["total_workers"]
    )
    feat["car_drove_alone_share_workers"] = (
        feat["car_drove_alone_workers"] / feat["total_workers"]
    )
    feat["carpooled_share_workers"] = feat["carpooled_workers"] / feat["total_workers"]
    feat["worked_from_home_share_workers"] = (
        feat["worked_from_home_workers"] / feat["total_workers"]
    )

    # Rates relative to population (optional scaling help).
    if feat["pop_population"].notna().any():
        # Avoid division by zero; keep NaN if population missing.
        feat["public_transit_workers_per_capita"] = feat["public_transit_workers"] / feat[
            "pop_population"
        ].where(feat["pop_population"] > 0)
    else:
        feat["public_transit_workers_per_capita"] = pd.NA

    # For completeness: car total.
    feat["car_total_workers"] = feat["car_drove_alone_workers"] + feat["carpooled_workers"]
    feat["car_total_share_workers"] = feat["car_total_workers"] / feat["total_workers"]

    # Sort for stable output.
    feat = feat.sort_values("zcta5")

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    feat.to_csv(out_csv, index=False)

    print(f"Wrote: {out_csv}")
    print(f"Rows: {len(feat)}")
    print("Feature columns:", [c for c in feat.columns if c != "zcta5"])


if __name__ == "__main__":
    main()

