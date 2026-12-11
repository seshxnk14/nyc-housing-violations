"""Run the citywide data audit and write compact, shareable reports.

Usage (from the repository root, after ``python3 -m pipeline.stage``):

    python3 -m pipeline.audit                 # every section
    python3 -m pipeline.audit --only status   # one or more sections by key

Outputs in ``reports/audit/``: ``AUDIT.md`` (read this), ``audit.json``
(headline numbers) and ``tables/*.csv`` (every table in full).
The staged database is opened read-only.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
import zlib
from pathlib import Path

from . import checks, config
from .report import Context, write_reports


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("PRAGMA cache_size=-2000000")
    # Cheap fingerprint of long text, used to find identical descriptions.
    db.create_function("crc", 1, lambda text: zlib.crc32(text.encode()) if text else 0, deterministic=True)
    return db


def build_building_totals(ctx: Context) -> None:
    """Per-building totals shared by the join and denominator checks (temporary table)."""
    ctx.db.execute(
        "CREATE TEMP TABLE bagg AS SELECT buildingid, MIN(boroid) boroid, COUNT(*) n, "
        "SUM(violationstatus='Open') n_open, "
        "SUM(violationstatus='Open' AND class IN ('B','C')) open_bc, "
        "SUM(violationstatus='Open' AND class='C') open_c, "
        "SUM(violationstatus='Open' AND class IN ('B','C') AND inspectiondate >= date(:snap, '-5 years')) open_bc_5y, "
        "SUM(violationstatus='Open' AND class='C' AND inspectiondate >= date(:snap, '-5 years')) open_c_5y "
        "FROM v GROUP BY buildingid", {"snap": ctx.snapshot})
    ctx.db.execute("CREATE INDEX bagg_id ON bagg(buildingid)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database", type=Path, default=config.STAGED_DB)
    parser.add_argument("--output", type=Path, default=config.AUDIT_DIR)
    parser.add_argument("--only", nargs="*", help="section keys to run (default: all)")
    args = parser.parse_args()
    if not args.database.exists():
        raise SystemExit(f"{args.database} not found. Run `python3 -m pipeline.stage` first.")

    db = connect(args.database)
    meta = dict(db.execute("SELECT key, value FROM meta"))
    staging = json.loads(meta["summary"])
    ctx = Context(db, meta["snapshot_date"], meta["coverage_base_date"], config.REFERENCE_DIR, staging)

    started = time.monotonic()
    build_building_totals(ctx)
    print(f"building totals    {time.monotonic() - started:6.1f} s", flush=True)

    sections = []
    for module in checks.ORDER:
        key = module.__name__.rsplit(".", 1)[-1]
        if args.only and key not in args.only:
            continue
        tick = time.monotonic()
        section = module.run(ctx)
        section.seconds = time.monotonic() - tick
        sections.append(section)
        print(f"{key:18s} {section.seconds:6.1f} s", flush=True)

    header = {
        "snapshot_date": ctx.snapshot,
        "coverage_base_date": ctx.base,
        "violation_rows": staging["violations"]["rows"],
        "building_rows": staging["buildings"]["rows"],
        "building_file": staging["buildings"]["file"],
        "building_file_sha256": staging["buildings"]["sha256"],
        "staged_utc": staging["staged_utc"],
        "audit_seconds": round(time.monotonic() - started, 1),
    }
    write_reports(sections, args.output, header)
    print(f"Wrote {args.output / 'AUDIT.md'} ({header['audit_seconds']} s)")


if __name__ == "__main__":
    main()
