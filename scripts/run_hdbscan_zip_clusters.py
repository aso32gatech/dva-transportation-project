#!/usr/bin/env python3
"""
Run normalization + HDBSCAN on ZIP-level modeling features.

Inputs:
  data/processed/zip_model_features.csv

Outputs:
  data/processed/zip_clusters.csv
  data/processed/zip_cluster_summary.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import hdbscan
from sklearn.preprocessing import StandardScaler


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    in_csv = project_root / "data" / "processed" / "zip_model_features.csv"
    out_clusters = project_root / "data" / "processed" / "zip_clusters.csv"
    out_summary = project_root / "data" / "processed" / "zip_cluster_summary.csv"

    parser = argparse.ArgumentParser(description="HDBSCAN clustering for ZIP features.")
    parser.add_argument("--min-cluster-size", type=int, default=50)
    parser.add_argument("--min-samples", type=int, default=10)
    parser.add_argument("--cluster-selection-epsilon", type=float, default=0.0)
    parser.add_argument("--out-clusters", type=Path, default=out_clusters)
    parser.add_argument("--out-summary", type=Path, default=out_summary)
    args = parser.parse_args()

    df = pd.read_csv(in_csv)
    if "zcta5" not in df.columns:
        raise SystemExit("Expected column 'zcta5' in zip_model_features.csv")

    # Standardize join key; pandas may infer as int and drop leading zeros.
    df["zcta5"] = df["zcta5"].astype(str).str.zfill(5)

    # Use all feature columns except the key.
    feature_cols = [c for c in df.columns if c != "zcta5"]
    X = df[feature_cols].copy()

    # Ensure numeric + drop rows that can’t be used.
    X = X.apply(pd.to_numeric, errors="coerce")
    usable_mask = X.notna().all(axis=1)
    df = df.loc[usable_mask].copy()
    X = X.loc[usable_mask].copy()

    # Normalize features (important before distance-based clustering).
    scaler = StandardScaler()
    Xn = scaler.fit_transform(X)

    clusterer = hdbscan.HDBSCAN(
        min_cluster_size=args.min_cluster_size,
        min_samples=args.min_samples,
        cluster_selection_epsilon=args.cluster_selection_epsilon,
        metric="euclidean",
    )
    clusterer.fit(Xn)

    labels = clusterer.labels_  # -1 means noise
    probs = getattr(clusterer, "probabilities_", None)
    if probs is None:
        # Fallback: no probabilities available
        probs = np.full(shape=len(labels), fill_value=np.nan)

    clusters = pd.DataFrame(
        {
            "zcta5": df["zcta5"].astype(str).str.zfill(5),
            "cluster_id": labels,
            "cluster_confidence": probs,
        }
    )
    args.out_clusters.parent.mkdir(parents=True, exist_ok=True)
    clusters.to_csv(args.out_clusters, index=False)

    # Summarize clusters for interpretation.
    # (Noise cluster_id=-1 will appear too; that is useful.)
    summary = df[["zcta5"] + feature_cols].copy()
    summary["cluster_id"] = clusters["cluster_id"].values
    cluster_sizes = clusters["cluster_id"].value_counts().sort_index()
    summary_centroids = summary.groupby("cluster_id")[feature_cols].mean().reset_index()
    summary_centroids["cluster_size"] = summary_centroids["cluster_id"].map(cluster_sizes.to_dict())

    # Put noise at the top for quick reading.
    summary_centroids["is_noise"] = (summary_centroids["cluster_id"] == -1).astype(int)
    summary_centroids = summary_centroids.sort_values(["is_noise", "cluster_size"], ascending=[False, True])
    summary_centroids = summary_centroids.drop(columns=["is_noise"])

    args.out_summary.parent.mkdir(parents=True, exist_ok=True)
    summary_centroids.to_csv(args.out_summary, index=False)

    print(f"Loaded rows: {len(df)} (usable)")
    print(f"Wrote: {args.out_clusters}")
    print(f"Wrote: {args.out_summary}")
    print("Cluster sizes:")
    print(cluster_sizes.to_string())


if __name__ == "__main__":
    main()

