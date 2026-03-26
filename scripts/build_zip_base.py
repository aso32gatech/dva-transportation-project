#!/usr/bin/env python3
"""
Build a national ZCTA-level base table from dva.sqlite.

Step 1 of the pipeline:
- Parse ACS-style GEO_ID from Population_by_ZIP (860Z200US + 5 digits)
  and Transport_by_Vehicles_Available (8600000US + 5 digits)
- Merge on zcta5 (5-character string, preserves leading zeros)
- Write CSV + optional SQLite table zip_base

Usage:
  python scripts/build_zip_base.py
  python scripts/build_zip_base.py --db path/to/dva.sqlite --out data/processed/zip_base.csv

  # Without dva.sqlite — use the original Census CSV exports (smaller submission):
  python scripts/build_zip_base.py \\
    --pop-csv "Population by ZIP/Population by ZIP.csv" \\
    --transport-csv "Transport by Vehicles Available/Transport by Vehicles Available.csv"
"""

from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

import pandas as pd

# ACS / Census API style GEO_ID prefixes seen in this project
_PREFIX_POP = "860Z200US"   # Decennial / ZCTA in Population_by_ZIP
_PREFIX_TR = "8600000US"  # ACS 5-year in Transport_by_Vehicles_Available

_NAME_ZCTA = re.compile(r"ZCTA5\s+(\d{5})\s*$", re.IGNORECASE)


def geo_id_to_zcta5(geo_id: object) -> str | None:
    """Return 5-digit ZCTA string or None if not parseable."""
    if geo_id is None or (isinstance(geo_id, float) and pd.isna(geo_id)):
        return None
    s = str(geo_id).strip()
    if s == "Geography" or not s:
        return None

    if s.startswith(_PREFIX_POP) and len(s) == len(_PREFIX_POP) + 5:
        tail = s[-5:]
        return tail if tail.isdigit() else None
    if s.startswith(_PREFIX_TR) and len(s) == len(_PREFIX_TR) + 5:
        tail = s[-5:]
        return tail if tail.isdigit() else None

    return None


def name_to_zcta5(name: object) -> str | None:
    """Fallback: 'ZCTA5 00601' -> '00601'."""
    if name is None or (isinstance(name, float) and pd.isna(name)):
        return None
    m = _NAME_ZCTA.search(str(name).strip())
    return m.group(1) if m else None


def add_zcta5(df: pd.DataFrame, geo_col: str = "GEO_ID", name_col: str = "NAME") -> pd.DataFrame:
    out = df.copy()
    from_geo = out[geo_col].map(geo_id_to_zcta5)
    from_name = out[name_col].map(name_to_zcta5)
    out["zcta5"] = from_geo.where(from_geo.notna(), from_name)
    return out


def merge_pop_transport(pop: pd.DataFrame, tr: pd.DataFrame) -> pd.DataFrame:
    """Merge population + transport tables after zcta5 is added (same logic sqlite or CSV)."""
    pop = add_zcta5(pop)
    tr = add_zcta5(tr)

    pop_ok = pop[pop["zcta5"].notna()].copy()
    tr_ok = tr[tr["zcta5"].notna()].copy()

    pop_ok = pop_ok.drop_duplicates(subset=["zcta5"], keep="first")
    tr_ok = tr_ok.drop_duplicates(subset=["zcta5"], keep="first")

    pop_ren = {c: f"pop_{c}" for c in pop_ok.columns if c != "zcta5"}
    tr_ren = {c: f"tr_{c}" for c in tr_ok.columns if c != "zcta5"}
    pop_ok = pop_ok.rename(columns=pop_ren)
    tr_ok = tr_ok.rename(columns=tr_ren)

    merged = pop_ok.merge(tr_ok, on="zcta5", how="outer", indicator=True)

    n_pop = merged["_merge"].isin(["left_only", "both"]).sum()
    n_tr = merged["_merge"].isin(["right_only", "both"]).sum()
    n_both = (merged["_merge"] == "both").sum()
    print(f"Population ZCTA rows (unique zcta5): {len(pop_ok)}")
    print(f"Transport ZCTA rows (unique zcta5): {len(tr_ok)}")
    print(f"Merged rows: {len(merged)} (both={n_both}, pop_only={n_pop - n_both}, tr_only={n_tr - n_both})")

    merged_out = merged.rename(columns={"_merge": "source_match"})
    merged_out["source_match"] = merged_out["source_match"].map(
        {"both": "both", "left_only": "population_only", "right_only": "transport_only"}
    )
    return merged_out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build merged national ZIP (ZCTA) base table.")
    parser.add_argument(
        "--pop-csv",
        type=Path,
        default=None,
        help="Population-by-ZIP CSV (Census export). If set with --transport-csv, --db is not used.",
    )
    parser.add_argument(
        "--transport-csv",
        type=Path,
        default=None,
        help="Transport-by-vehicles CSV (Census export). If set with --pop-csv, --db is not used.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "dva.sqlite",
        help="Path to dva.sqlite",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data" / "processed" / "zip_base.csv",
        help="Output CSV path",
    )
    parser.add_argument(
        "--write-sqlite-table",
        action="store_true",
        help="Also CREATE TABLE zip_base in the same SQLite file (replaces if exists).",
    )
    args = parser.parse_args()

    use_csv = args.pop_csv is not None and args.transport_csv is not None
    if (args.pop_csv is None) ^ (args.transport_csv is None):
        raise SystemExit("Provide both --pop-csv and --transport-csv, or neither (to use --db).")

    if not use_csv and not args.db.is_file():
        raise SystemExit(f"Database not found: {args.db}")

    args.out.parent.mkdir(parents=True, exist_ok=True)

    if use_csv:
        if not args.pop_csv.is_file():
            raise SystemExit(f"Population CSV not found: {args.pop_csv}")
        if not args.transport_csv.is_file():
            raise SystemExit(f"Transport CSV not found: {args.transport_csv}")
        pop = pd.read_csv(args.pop_csv)
        tr = pd.read_csv(args.transport_csv)
        merged_out = merge_pop_transport(pop, tr)
    else:
        conn = sqlite3.connect(str(args.db))
        pop = pd.read_sql_query("SELECT * FROM Population_by_ZIP", conn)
        tr = pd.read_sql_query("SELECT * FROM Transport_by_Vehicles_Available", conn)
        conn.close()
        merged_out = merge_pop_transport(pop, tr)

    merged_out.to_csv(args.out, index=False)
    print(f"Wrote: {args.out}")

    if args.write_sqlite_table:
        conn = sqlite3.connect(str(args.db))
        merged_out.to_sql("zip_base", conn, if_exists="replace", index=False)
        conn.close()
        print("SQLite table 'zip_base' created (replaced if existed).")


if __name__ == "__main__":
    main()
