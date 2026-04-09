#!/usr/bin/env python3
"""
Export ZIP-level quadrant labels + simple Good/Bad interpretations for reporting/maps.

Inputs:
  data/processed/zip_need_efficiency_table.csv

Outputs:
  data/processed/zip_quadrant_for_map.csv
  data/processed/zip_good_bad_summary.csv
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    proc = project_root / "data" / "processed"

    in_table = proc / "zip_need_efficiency_table.csv"
    out_map = proc / "zip_quadrant_for_map.csv"
    out_summary = proc / "zip_good_bad_summary.csv"

    df = pd.read_csv(in_table)
    df["zcta5"] = df["zcta5"].astype(str).str.zfill(5)

    # Keep a small, map-friendly schema.
    keep_cols = [
        "zcta5",
        "quadrant",
        "need_level",
        "efficiency_level",
        "need_metric",
        "efficiency_metric",
        "threshold_scope",
        "efficiency_metric_mode",
        "matrix_tiers",
        "pop_stratum",
        "public_transit_share_workers",
        "zip_alloc_report_length_miles",
        "cluster_id",
        "cluster_confidence",
        "need_is_noise",
    ]
    keep_cols_existing = [c for c in keep_cols if c in df.columns]
    map_df = df[keep_cols_existing].copy()

    # Simple interpretability layer for the writeup.
    # "Bad" = low efficiency when need is high (underserved).
    # Everything else is "Not Bad" (either adequate, or efficient but low-priority).
    map_df["good_bad_label"] = np.where(
        map_df["quadrant"] == "Low Efficiency / High Need",
        "Bad (underserved)",
        "Not Bad",
    )

    map_df.to_csv(out_map, index=False)

    summary = (
        map_df.groupby("good_bad_label")
        .agg(zip_count=("zcta5", "nunique"))
        .reset_index()
        .sort_values("zip_count", ascending=False)
    )
    summary.to_csv(out_summary, index=False)

    print(f"Wrote: {out_map}")
    print(f"Wrote: {out_summary}")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()

