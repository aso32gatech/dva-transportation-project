#!/usr/bin/env python3
"""
Build ZIP-level "efficiency/access" proxy features using stop locations.

Logic:
1) Spatially assign each NTM stop point to a ZCTA polygon (zcta5).
2) For each (zcta5, ntd_id), compute a stop-share weight:
     weight = stop_count(zcta5, ntd_id) / total_stops(ntd_id)
3) Aggregate NTD metrics at agency/ntd_id level (fares, failures, service miles).
4) Allocate each NTD metric to ZIPs using the stop-share weight.

Outputs:
  data/processed/zip_efficiency_access_features.csv

Note:
Your SQLite schema has stop point coordinates, but route line geometry may not be available,
so this is a stop-based allocation proxy.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd


def clean_moneyish(s: pd.Series) -> pd.Series:
    # SQLite exports sometimes include "$" and commas (e.g., "$5,295,099").
    # Keep digits, minus, and a single decimal point.
    ss = s.astype(str).str.strip()
    ss = ss.replace("nan", pd.NA)
    ss = ss.str.replace(r"[^0-9.\-]", "", regex=True)
    return pd.to_numeric(ss, errors="coerce")


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    db_path = project_root / "dva.sqlite"

    out_csv = project_root / "data" / "processed" / "zip_efficiency_access_features.csv"

    zcta_shp = project_root / "ZIP Shape Files" / "tl_2020_us_zcta520.shp"

    parser = argparse.ArgumentParser(description="Stop-based ZIP efficiency/access allocation.")
    parser.add_argument("--debug-n", type=int, default=0, help="If >0, only process first N stops.")
    parser.add_argument("--predicate", type=str, default="within", help="GeoPandas predicate for points-in-polygons.")
    args = parser.parse_args()

    if not db_path.is_file():
        raise SystemExit(f"Missing database: {db_path}")
    if not zcta_shp.is_file():
        raise SystemExit(f"Missing ZCTA shapefile: {zcta_shp}")

    conn = sqlite3.connect(str(db_path))

    # 1) Load ZIP polygons
    zctas = gpd.read_file(str(zcta_shp), columns=["ZCTA5CE20", "geometry"])
    zctas = zctas.rename(columns={"ZCTA5CE20": "zcta5"})
    zctas["zcta5"] = zctas["zcta5"].astype(str).str.zfill(5)
    zctas = zctas[["zcta5", "geometry"]]

    # 2) Load stops
    stops = pd.read_sql_query(
        """
        SELECT
          ntd_id,
          stop_id,
          stop_lat,
          stop_lon
        FROM NTM_NTAD_National_Transit_Map_Stops
        WHERE ntd_id IS NOT NULL
          AND stop_lat IS NOT NULL
          AND stop_lon IS NOT NULL
        """,
        conn,
    )

    if args.debug_n and args.debug_n > 0:
        stops = stops.head(args.debug_n).copy()

    # If there are any text-like issues, coerce to numeric.
    stops["stop_lat"] = pd.to_numeric(stops["stop_lat"], errors="coerce")
    stops["stop_lon"] = pd.to_numeric(stops["stop_lon"], errors="coerce")
    stops = stops.dropna(subset=["stop_lat", "stop_lon", "ntd_id", "stop_id"])

    # 3) Create stop points (assumed EPSG:4326 for lat/lon) then reproject to polygon CRS (EPSG:4269)
    pts = gpd.GeoDataFrame(
        stops,
        geometry=gpd.points_from_xy(stops["stop_lon"], stops["stop_lat"]),
        crs="EPSG:4326",
    ).to_crs(zctas.crs)

    # 4) Spatial join: stop point -> ZCTA polygon
    joined = gpd.sjoin(
        pts,
        zctas,
        how="left",
        predicate=args.predicate,
    )
    # joined has zcta5 plus the original stop columns.
    joined = joined.drop(columns=[c for c in joined.columns if c.startswith("index_")], errors="ignore")
    joined = joined.drop(columns=["geometry"], errors="ignore")

    joined = joined.dropna(subset=["zcta5"])
    joined["zcta5"] = joined["zcta5"].astype(str).str.zfill(5)

    # 5) Compute stop-share weights per (zcta5, ntd_id)
    stop_counts = (
        joined.groupby(["zcta5", "ntd_id"])["stop_id"]
        .nunique()
        .reset_index(name="stop_count")
    )
    total_stops = (
        stop_counts.groupby("ntd_id")["stop_count"]
        .sum()
        .reset_index(name="total_stop_count")
    )
    stop_weights = stop_counts.merge(total_stops, on="ntd_id", how="left")
    stop_weights["weight"] = stop_weights["stop_count"] / stop_weights["total_stop_count"]

    # 6) Load agency-level NTD metrics to allocate
    # Service miles (already numeric in schema)
    transit = pd.read_sql_query(
        """
        SELECT
          "NTD ID" AS ntd_id,
          SUM("Linear Miles") AS linear_miles,
          SUM("Lane Miles") AS lane_miles,
          SUM("Track Miles") AS track_miles
        FROM NTDtransit
        GROUP BY "NTD ID"
        """,
        conn,
    )

    report = pd.read_sql_query(
        """
        SELECT
          "NTD ID" AS ntd_id,
          SUM("Length in Miles") AS report_length_miles
        FROM NTDreport
        GROUP BY "NTD ID"
        """,
        conn,
    )

    fare = pd.read_sql_query(
        """
        SELECT
          "NTD ID" AS ntd_id,
          "Total Fares" AS total_fares
        FROM NTDfare
        WHERE "Total Fares" IS NOT NULL
        """,
        conn,
    )
    fare["total_fares"] = clean_moneyish(fare["total_fares"])
    fare = fare.groupby("ntd_id", as_index=False)["total_fares"].sum()

    vehicle = pd.read_sql_query(
        """
        SELECT
          "NTD ID" AS ntd_id,
          "Total Failures" AS total_failures
        FROM NTDvehicle
        WHERE "Total Failures" IS NOT NULL
        """,
        conn,
    )
    vehicle["total_failures"] = pd.to_numeric(
        vehicle["total_failures"].astype(str).str.replace(r"[^0-9.\\-]", "", regex=True),
        errors="coerce",
    )
    vehicle = vehicle.groupby("ntd_id", as_index=False)["total_failures"].sum()

    conn.close()

    metrics = transit.merge(report, on="ntd_id", how="outer").merge(fare, on="ntd_id", how="outer").merge(
        vehicle, on="ntd_id", how="outer"
    )

    # 7) Allocate metrics to ZIPs using stop weights
    stop_weights = stop_weights.merge(metrics, on="ntd_id", how="left")

    for col in ["linear_miles", "lane_miles", "track_miles", "report_length_miles", "total_fares", "total_failures"]:
        if col in stop_weights.columns:
            stop_weights[f"alloc_{col}"] = stop_weights[col] * stop_weights["weight"]

    # 8) Aggregate to ZIP level
    # Some alloc_* columns might not exist if upstream metrics were missing.
    cols = []
    base = stop_weights.groupby("zcta5").agg(
        zip_total_stops=("stop_count", "sum"),
        zip_agency_count=("ntd_id", "nunique"),
    ).reset_index()
    cols.append(base)
    for out_col, src_col in [
        ("zip_alloc_linear_miles", "alloc_linear_miles"),
        ("zip_alloc_report_length_miles", "alloc_report_length_miles"),
        ("zip_alloc_total_fares", "alloc_total_fares"),
        ("zip_alloc_total_failures", "alloc_total_failures"),
    ]:
        if src_col in stop_weights.columns:
            part = stop_weights.groupby("zcta5")[src_col].sum().reset_index(name=out_col)
            cols.append(part)

    # Merge all parts
    zip_features = cols[0]
    for part in cols[1:]:
        zip_features = zip_features.merge(part, on="zcta5", how="left")

    zip_features = zip_features.sort_values("zcta5")
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    zip_features.to_csv(out_csv, index=False)

    print(f"Stops processed: {len(stops)}")
    print(f"Stops assigned to ZCTAs: {len(joined)}")
    print(f"Wrote: {out_csv}")
    print(f"ZIP rows: {len(zip_features)}")


if __name__ == "__main__":
    main()

