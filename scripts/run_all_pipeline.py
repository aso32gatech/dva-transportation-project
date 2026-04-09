#!/usr/bin/env python3
"""
Single entrypoint to reproduce the full ZIP-level pipeline.

This is designed for school submissions and reproducibility:
  one command -> the expected processed CSV outputs.

By default, it does NOT export heavy GeoJSON/GPKG map layers.
For mapping, use QGIS with the ZIP-level CSV outputs.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> None:
    print("\n==>", " ".join(cmd))
    subprocess.check_call(cmd)


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    scripts_dir = project_root / "scripts"

    default_pop_csv = project_root / "Population by ZIP" / "Population by ZIP.csv"
    default_transport_csv = (
        project_root / "Transport by Vehicles Available" / "Transport by Vehicles Available.csv"
    )

    parser = argparse.ArgumentParser(description="Run full ZIP pipeline.")
    parser.add_argument("--min-cluster-size", type=int, default=50)
    parser.add_argument("--min-samples", type=int, default=10)
    parser.add_argument(
        "--from-csv",
        action="store_true",
        help=(
            "Build zip_base from Census CSVs (Population + Transport) instead of dva.sqlite. "
            "Step 4 still needs dva.sqlite for NTM/NTD unless you change that script."
        ),
    )
    parser.add_argument(
        "--matrix-tiers",
        type=int,
        choices=(2, 3),
        default=3,
        help="Need×efficiency tiers per axis: 2=Low/High, 3=Low/Medium/High (default 3).",
    )
    parser.add_argument(
        "--scope",
        choices=("national", "pop_tertile"),
        default="pop_tertile",
        help=(
            "Threshold scope: pop_tertile (default, peers by ZCTA population tier) or national "
            "(single US-wide cutoffs)."
        ),
    )
    parser.add_argument(
        "--efficiency-mode",
        choices=("raw", "per_capita", "per_worker"),
        default="per_worker",
        help=(
            "How to scale allocated NTD miles before binning: per_worker (default), per_capita, or raw."
        ),
    )
    args = parser.parse_args()

    # Step 1
    if args.from_csv:
        if not default_pop_csv.is_file() or not default_transport_csv.is_file():
            raise SystemExit(
                "CSV inputs not found. Expected:\n"
                f"  {default_pop_csv}\n"
                f"  {default_transport_csv}\n"
                "Or run without --from-csv and use dva.sqlite."
            )
        run(
            [
                sys.executable,
                str(scripts_dir / "build_zip_base.py"),
                "--pop-csv",
                str(default_pop_csv),
                "--transport-csv",
                str(default_transport_csv),
            ]
        )
    else:
        run([sys.executable, str(scripts_dir / "build_zip_base.py")])
    # Step 2
    run([sys.executable, str(scripts_dir / "prepare_zip_model_features.py")])
    # Step 3 (need clustering)
    run(
        [
            sys.executable,
            str(scripts_dir / "run_hdbscan_zip_clusters.py"),
            "--min-cluster-size",
            str(args.min_cluster_size),
            "--min-samples",
            str(args.min_samples),
        ]
    )
    # Step 4 (efficiency/access proxy via stop-based spatial allocation)
    run([sys.executable, str(scripts_dir / "build_zip_efficiency_access_from_stops.py")])
    # Step 5 (merge + quadrant labels)
    run(
        [
            sys.executable,
            str(scripts_dir / "build_zip_need_efficiency_table.py"),
            "--matrix-tiers",
            str(args.matrix_tiers),
            "--scope",
            args.scope,
            "--efficiency-mode",
            args.efficiency_mode,
        ]
    )
    # Step 6 (map-ready CSV + good/bad label summary)
    run([sys.executable, str(scripts_dir / "export_zip_quadrant_and_scores.py")])

    print("\nPipeline complete. Key outputs:")
    print("- data/processed/zip_need_efficiency_table.csv")
    print("- data/processed/zip_quadrant_for_map.csv")
    print("- data/processed/zip_good_bad_summary.csv")


if __name__ == "__main__":
    main()

