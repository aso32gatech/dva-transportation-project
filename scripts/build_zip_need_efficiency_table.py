#!/usr/bin/env python3
"""
Merge ZIP-level need + efficiency/access proxy features and derive a 4-quadrant label.

Inputs:
  - data/processed/zip_model_features.csv (need features)
  - data/processed/zip_efficiency_access_features.csv (efficiency/access proxy)
  - data/processed/zip_clusters.csv (need-side HDBSCAN cluster labels; cluster_id may be -1 noise)

Outputs:
  - data/processed/zip_need_efficiency_table.csv
  - data/processed/zip_quadrant_summary.csv
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def as_num(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c not in out.columns:
            continue
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    proc = project_root / "data" / "processed"

    need_csv = proc / "zip_model_features.csv"
    eff_csv = proc / "zip_efficiency_access_features.csv"
    cluster_csv = proc / "zip_clusters.csv"

    out_table = proc / "zip_need_efficiency_table.csv"
    out_summary = proc / "zip_quadrant_summary.csv"

    need = pd.read_csv(need_csv)
    eff = pd.read_csv(eff_csv)
    clusters = pd.read_csv(cluster_csv)

    # Normalize key type.
    for df in (need, eff, clusters):
        df["zcta5"] = df["zcta5"].astype(str).str.zfill(5)

    merged = need.merge(eff, on="zcta5", how="left").merge(clusters, on="zcta5", how="left")

    # Fill missing efficiency allocations as zeros (no assigned stops => no proxy efficiency).
    eff_cols = [
        "zip_total_stops",
        "zip_agency_count",
        "zip_alloc_linear_miles",
        "zip_alloc_report_length_miles",
        "zip_alloc_total_fares",
        "zip_alloc_total_failures",
    ]
    merged = as_num(merged, eff_cols + ["public_transit_share_workers", "public_transit_workers_per_capita"])
    for c in eff_cols:
        if c in merged.columns:
            merged[c] = merged[c].fillna(0.0)

    # Also ensure need columns are numeric.
    merged = as_num(merged, ["public_transit_share_workers", "public_transit_workers_per_capita"])

    # Derive scalar "need" and "efficiency" metrics for quadrant labeling.
    # - Need: transit-oriented share of workers.
    merged["need_metric"] = merged["public_transit_share_workers"]

    # - Efficiency/access proxy: allocated service length (report_length_miles).
    #   (If you later add better efficiency metrics, swap this one line.)
    merged["efficiency_metric"] = merged["zip_alloc_report_length_miles"]

    # Split into high/low using medians (robust, easy to explain).
    # Many ZIPs have zeros for either metric; using median collapses categories to "High".
    # Instead, define "High" as being in the top quantile among *non-zero* values.
    high_q = 0.75

    need_pos = merged.loc[merged["need_metric"] > 0, "need_metric"]
    eff_pos = merged.loc[merged["efficiency_metric"] > 0, "efficiency_metric"]

    need_thr = float(need_pos.quantile(high_q)) if len(need_pos) > 0 else 0.0
    eff_thr = float(eff_pos.quantile(high_q)) if len(eff_pos) > 0 else 0.0

    merged["need_level"] = np.where(
        merged["need_metric"] >= need_thr, "High Need", "Low Need"
    )
    merged["efficiency_level"] = np.where(
        merged["efficiency_metric"] >= eff_thr, "High Efficiency", "Low Efficiency"
    )
    merged["quadrant"] = merged["efficiency_level"] + " / " + merged["need_level"]

    # Extra flags from HDBSCAN (optional for reporting).
    merged["need_cluster_id"] = merged["cluster_id"]
    merged["need_is_noise"] = merged["cluster_id"].fillna(-1).astype(int) == -1

    # Save full table.
    merged.to_csv(out_table, index=False)

    # Quadrant summary.
    summary = (
        merged.groupby("quadrant")
        .agg(
            zip_count=("zcta5", "nunique"),
            need_metric_mean=("need_metric", "mean"),
            efficiency_metric_mean=("efficiency_metric", "mean"),
            noise_share=("need_is_noise", "mean"),
        )
        .reset_index()
        .sort_values("zip_count", ascending=False)
    )
    summary.to_csv(out_summary, index=False)

    print(f"Wrote: {out_table}")
    print(f"Wrote: {out_summary}")
    print(
        "High thresholds used (top quantile among non-zero):",
        {"high_q": high_q, "need_thr": need_thr, "eff_thr": eff_thr},
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()

