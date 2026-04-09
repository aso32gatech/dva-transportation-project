#!/usr/bin/env python3
"""
Merge ZIP-level need + efficiency/access proxy features and derive a need × efficiency label.

Supports:
  - 2×2 (Low/High each axis) or 3×3 (Low/Medium/High) via --matrix-tiers.
  - Efficiency metric tuning: raw NTD-allocated miles, per resident, or per worker.
  - Threshold scope: national, or within ZCTA population tertials ("peer" groups) so
    similarly sized places are compared to each other (reduces all large metros landing
    in the same need/efficiency bucket).

Inputs:
  - data/processed/zip_model_features.csv (need features; includes pop + workers)
  - data/processed/zip_efficiency_access_features.csv
  - data/processed/zip_clusters.csv

Outputs:
  - data/processed/zip_need_efficiency_table.csv
  - data/processed/zip_quadrant_summary.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

MIN_POSITIVE_FOR_STRATUM = 30  # fall back to national tertiles if a group is too sparse


def as_num(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c not in out.columns:
            continue
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def _two_level_labels(metric: pd.Series, high_q: float) -> np.ndarray:
    pos = metric[metric > 0]
    thr = float(pos.quantile(high_q)) if len(pos) > 0 else 0.0
    m = metric.to_numpy()
    out = np.where(m >= thr, "High", "Low")
    out[m <= 0] = "Low"
    return out


def _three_level_labels(metric: pd.Series, low_q: float, high_q: float) -> np.ndarray:
    pos = metric[metric > 0]
    if len(pos) == 0:
        t1 = t2 = 0.0
    else:
        t1 = float(pos.quantile(low_q))
        t2 = float(pos.quantile(high_q))
    m = metric.to_numpy()
    out = np.full(len(m), "Low", dtype=object)
    pos_mask = m > 0
    out[pos_mask & (m <= t1)] = "Low"
    out[pos_mask & (m > t1) & (m <= t2)] = "Medium"
    out[pos_mask & (m > t2)] = "High"
    return out


def _suffix_labels(base: np.ndarray, low: str, med: str | None, high: str) -> pd.Series:
    if med is None:
        return pd.Series(np.where(base == "High", high, low), dtype=object)
    return pd.Series(
        np.select(
            [base == "Low", base == "Medium", base == "High"],
            [low, med, high],
            default=low,
        ),
        dtype=object,
    )


def build_efficiency_metric(merged: pd.DataFrame, mode: str) -> pd.Series:
    miles = merged["zip_alloc_report_length_miles"].astype(float)
    if mode == "raw":
        return miles
    pop = merged["pop_population"].fillna(0).clip(lower=1)
    tw = merged["total_workers"].fillna(0).clip(lower=1)
    if mode == "per_capita":
        return miles / pop
    if mode == "per_worker":
        return miles / tw
    raise ValueError(mode)


def assign_pop_stratum(pop: pd.Series) -> pd.Series:
    """Tertiles of ZCTA population (0 = smallest third, 2 = largest third)."""
    p = pd.to_numeric(pop, errors="coerce").fillna(0)
    try:
        s = pd.qcut(p.rank(method="first"), q=3, labels=[0, 1, 2])
        return pd.Series(s.astype(int), index=pop.index)
    except ValueError:
        return pd.Series(0, index=pop.index)


def axis_labels(
    metric: pd.Series,
    *,
    matrix_tiers: int,
    scope: str,
    pop_stratum: pd.Series | None,
    high_q: float,
    tier_low_q: float,
    tier_high_q: float,
) -> np.ndarray:
    """Low / (Medium) / High base labels; pop_tertile uses national where a stratum is too sparse."""
    if scope == "national":
        if matrix_tiers == 2:
            return _two_level_labels(metric, high_q)
        return _three_level_labels(metric, tier_low_q, tier_high_q)

    assert pop_stratum is not None
    if matrix_tiers == 2:
        national = _two_level_labels(metric, high_q)
    else:
        national = _three_level_labels(metric, tier_low_q, tier_high_q)
    out = np.array(national, dtype=object)
    for g in (0, 1, 2):
        idx = (pop_stratum == g).to_numpy()
        if not idx.any():
            continue
        sub = metric.loc[idx]
        pos = sub[sub > 0]
        if len(pos) < MIN_POSITIVE_FOR_STRATUM:
            continue
        if matrix_tiers == 2:
            local = _two_level_labels(sub, high_q)
        else:
            local = _three_level_labels(sub, tier_low_q, tier_high_q)
        out[idx] = local
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build need × efficiency matrix labels.")
    parser.add_argument(
        "--matrix-tiers",
        type=int,
        choices=(2, 3),
        default=3,
        help="2 = Low/High each axis; 3 = Low/Medium/High (default).",
    )
    parser.add_argument(
        "--scope",
        choices=("national", "pop_tertile"),
        default="pop_tertile",
        help=(
            "pop_tertile (default): tertiles within each ZCTA population third (peer-sized ZIPs); "
            "fallback to national if a tier is sparse. national: single US-wide cutoffs."
        ),
    )
    parser.add_argument(
        "--efficiency-mode",
        choices=("raw", "per_capita", "per_worker"),
        default="per_worker",
        help=(
            "per_worker (default): miles/workers. per_capita: miles/population. "
            "raw: allocated NTD report miles only."
        ),
    )
    parser.add_argument(
        "--high-q",
        type=float,
        default=0.75,
        help="For matrix-tiers=2, quantile among positive values for 'High' (default 0.75).",
    )
    parser.add_argument(
        "--tier-low-q",
        type=float,
        default=1 / 3,
        help="For matrix-tiers=3, lower tertile bound among positive values (default 1/3).",
    )
    parser.add_argument(
        "--tier-high-q",
        type=float,
        default=2 / 3,
        help="For matrix-tiers=3, upper tertile bound among positive values (default 2/3).",
    )
    args = parser.parse_args()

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

    for df in (need, eff, clusters):
        df["zcta5"] = df["zcta5"].astype(str).str.zfill(5)

    merged = need.merge(eff, on="zcta5", how="left").merge(clusters, on="zcta5", how="left")

    eff_cols = [
        "zip_total_stops",
        "zip_agency_count",
        "zip_alloc_linear_miles",
        "zip_alloc_report_length_miles",
        "zip_alloc_total_fares",
        "zip_alloc_total_failures",
    ]
    merged = as_num(
        merged,
        eff_cols + ["public_transit_share_workers", "public_transit_workers_per_capita", "pop_population", "total_workers"],
    )
    for c in eff_cols:
        if c in merged.columns:
            merged[c] = merged[c].fillna(0.0)

    merged = as_num(merged, ["public_transit_share_workers", "public_transit_workers_per_capita"])

    merged["need_metric"] = merged["public_transit_share_workers"]
    merged["efficiency_metric"] = build_efficiency_metric(merged, args.efficiency_mode)

    pop_stratum: pd.Series | None = None
    if args.scope == "pop_tertile":
        merged["pop_stratum"] = assign_pop_stratum(merged["pop_population"])
        pop_stratum = merged["pop_stratum"]

    need_base = axis_labels(
        merged["need_metric"],
        matrix_tiers=args.matrix_tiers,
        scope=args.scope,
        pop_stratum=pop_stratum,
        high_q=args.high_q,
        tier_low_q=args.tier_low_q,
        tier_high_q=args.tier_high_q,
    )
    eff_base = axis_labels(
        merged["efficiency_metric"],
        matrix_tiers=args.matrix_tiers,
        scope=args.scope,
        pop_stratum=pop_stratum,
        high_q=args.high_q,
        tier_low_q=args.tier_low_q,
        tier_high_q=args.tier_high_q,
    )

    if args.matrix_tiers == 2:
        merged["need_level"] = _suffix_labels(need_base, "Low Need", None, "High Need")
        merged["efficiency_level"] = _suffix_labels(eff_base, "Low Efficiency", None, "High Efficiency")
    else:
        merged["need_level"] = _suffix_labels(need_base, "Low Need", "Medium Need", "High Need")
        merged["efficiency_level"] = _suffix_labels(
            eff_base, "Low Efficiency", "Medium Efficiency", "High Efficiency"
        )

    merged["quadrant"] = merged["efficiency_level"] + " / " + merged["need_level"]
    merged["threshold_scope"] = args.scope
    merged["efficiency_metric_mode"] = args.efficiency_mode
    merged["matrix_tiers"] = args.matrix_tiers

    merged["need_cluster_id"] = merged["cluster_id"]
    merged["need_is_noise"] = merged["cluster_id"].fillna(-1).astype(int) == -1

    merged.to_csv(out_table, index=False)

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
        "Settings:",
        {
            "matrix_tiers": args.matrix_tiers,
            "scope": args.scope,
            "efficiency_mode": args.efficiency_mode,
            "high_q": args.high_q,
            "tier_low_q": args.tier_low_q,
            "tier_high_q": args.tier_high_q,
        },
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
