"""Regression checks against the verified Staten Island extract and 185 Park Hill Avenue.

Usage (from the repository root, after staging):

    python3 -m pipeline.benchmarks

These figures were reconciled against the original download during prototype
development. They apply to this snapshot; they are not expected to hold after a
refresh or a change of analytical definitions.

Age-dependent figures that used the prototype's December 1 reference date are
re-derived here against the fixed snapshot date (2026-11-30) and reported as
INFO, not as PASS/FAIL.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from . import config

SI = 5
PARK_HILL = 812537
SI_FILTER = {"buildings": 2138, "open_c": 9031, "open_c_no_issue": 31}


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.execute("PRAGMA cache_size=-500000")
    return db


def check(name: str, got, expected, results: list, tol: int = 0) -> None:
    ok = abs(got - expected) <= tol if isinstance(got, (int, float)) else got == expected
    results.append({"name": name, "expected": expected, "got": got, "pass": ok})
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}: got {got:,}" if isinstance(got, int) else f"  [{mark}] {name}: got {got} (expected {expected})")


def info(name: str, value, note: str = "") -> None:
    print(f"  [INFO] {name}: {value:,}" + (f"  ({note})" if note else "") if isinstance(value, int) else f"  [INFO] {name}: {value}" + (f"  ({note})" if note else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database", type=Path, default=config.STAGED_DB)
    parser.add_argument("--output", type=Path, default=config.AUDIT_DIR / "benchmarks.json")
    args = parser.parse_args()
    if not args.database.exists():
        raise SystemExit(f"{args.database} not found. Run `python3 -m pipeline.stage` first.")

    db = connect(args.database)
    snap = db.execute("SELECT value FROM meta WHERE key='snapshot_date'").fetchone()[0]
    results: list = []

    print(f"Snapshot date {snap}")
    print("\nStaten Island totals")
    rows = db.execute("SELECT COUNT(*) FROM v WHERE boroid=?", (SI,)).fetchone()[0]
    check("SI violation records", rows, 193_624, results)
    check("SI buildings with records",
          db.execute("SELECT COUNT(DISTINCT buildingid) FROM v WHERE boroid=?", (SI,)).fetchone()[0],
          10_059, results)
    check("SI open",
          db.execute("SELECT COUNT(*) FROM v WHERE boroid=? AND violationstatus='Open'", (SI,)).fetchone()[0],
          71_803, results)
    check("SI closed",
          db.execute("SELECT COUNT(*) FROM v WHERE boroid=? AND violationstatus='Close'", (SI,)).fetchone()[0],
          121_821, results)
    for cls, expected in (("A", 35_290), ("B", 98_012), ("C", 35_615), ("I", 24_707)):
        check(f"SI class {cls}",
              db.execute("SELECT COUNT(*) FROM v WHERE boroid=? AND class=?", (SI, cls)).fetchone()[0],
              expected, results)
    check("SI duplicate violation IDs",
          db.execute("SELECT COUNT(*) FROM (SELECT violationid FROM v WHERE boroid=? "
                     "GROUP BY violationid HAVING COUNT(*)>1)", (SI,)).fetchone()[0],
          0, results)

    print("\nStaten Island date ranges")
    check("SI earliest inspection date",
          db.execute("SELECT MIN(inspectiondate) FROM v WHERE boroid=?", (SI,)).fetchone()[0],
          "1976-04-06", results)
    check("SI latest inspection date",
          db.execute("SELECT MAX(inspectiondate) FROM v WHERE boroid=?", (SI,)).fetchone()[0],
          "2026-11-29", results)
    check("SI earliest notice issue date",
          db.execute("SELECT MIN(novissueddate) FROM v WHERE boroid=? AND novissueddate IS NOT NULL", (SI,)).fetchone()[0],
          "1974-07-09", results)
    check("SI latest notice issue date",
          db.execute("SELECT MAX(novissueddate) FROM v WHERE boroid=?", (SI,)).fetchone()[0],
          "2026-11-27", results)
    # Status dates before 1960 are treated as invalid in the prototype audit.
    check("SI earliest valid status date",
          db.execute("SELECT MIN(currentstatusdate) FROM v WHERE boroid=? AND currentstatusdate>='1960-01-01'",
                     (SI,)).fetchone()[0],
          "1979-06-15", results)
    check("SI invalid current-status dates",
          db.execute("SELECT COUNT(*) FROM v WHERE boroid=? AND currentstatusdate IS NOT NULL "
                     "AND (currentstatusdate < '1960-01-01' OR currentstatusdate > ?)",
                     (SI, snap)).fetchone()[0],
          3, results)
    check("SI missing notice issue dates",
          db.execute("SELECT COUNT(*) FROM v WHERE boroid=? AND novissueddate IS NULL", (SI,)).fetchone()[0],
          24_972, results)

    print("\nStaten Island Class C filter (any age, no recent-findings restriction)")
    buildings = db.execute(
        "SELECT COUNT(*) FROM (SELECT buildingid FROM v WHERE boroid=? AND class='C' "
        "AND violationstatus='Open' GROUP BY buildingid)", (SI,)).fetchone()[0]
    open_c = db.execute(
        "SELECT COUNT(*) FROM v WHERE boroid=? AND class='C' AND violationstatus='Open'", (SI,)).fetchone()[0]
    open_c_no = db.execute(
        "SELECT COUNT(*) FROM v WHERE boroid=? AND class='C' AND violationstatus='Open' "
        "AND novissueddate IS NULL", (SI,)).fetchone()[0]
    check("SI buildings with open Class C", buildings, SI_FILTER["buildings"], results)
    check("SI open Class C records", open_c, SI_FILTER["open_c"], results)
    check("SI open Class C with no issue date", open_c_no, SI_FILTER["open_c_no_issue"], results)

    print(f"\n185 Park Hill Avenue (building {PARK_HILL})")
    check("total records",
          db.execute("SELECT COUNT(*) FROM v WHERE buildingid=?", (PARK_HILL,)).fetchone()[0],
          2_774, results)
    check("open records",
          db.execute("SELECT COUNT(*) FROM v WHERE buildingid=? AND violationstatus='Open'",
                     (PARK_HILL,)).fetchone()[0],
          363, results)
    check("closed records",
          db.execute("SELECT COUNT(*) FROM v WHERE buildingid=? AND violationstatus='Close'",
                     (PARK_HILL,)).fetchone()[0],
          2_411, results)
    check("distinct inspection dates",
          db.execute("SELECT COUNT(DISTINCT inspectiondate) FROM v WHERE buildingid=?",
                     (PARK_HILL,)).fetchone()[0],
          333, results)
    check("reissued records",
          db.execute("SELECT COUNT(*) FROM v WHERE buildingid=? AND novtype='Reissued'",
                     (PARK_HILL,)).fetchone()[0],
          2, results)
    for cls, expected in (("A", 44), ("B", 183), ("C", 136), ("I", 0)):
        check(f"open class {cls}",
              db.execute("SELECT COUNT(*) FROM v WHERE buildingid=? AND violationstatus='Open' AND class=?",
                         (PARK_HILL, cls)).fetchone()[0],
              expected, results)
    check("open B+C",
          db.execute("SELECT COUNT(*) FROM v WHERE buildingid=? AND violationstatus='Open' AND class IN ('B','C')",
                     (PARK_HILL,)).fetchone()[0],
          319, results)
    check("distinct dates with B/C findings",
          db.execute("SELECT COUNT(DISTINCT inspectiondate) FROM v WHERE buildingid=? AND class IN ('B','C')",
                     (PARK_HILL,)).fetchone()[0],
          316, results)
    check("oldest issue date among open records",
          db.execute("SELECT MIN(novissueddate) FROM v WHERE buildingid=? AND violationstatus='Open' "
                     "AND novissueddate IS NOT NULL", (PARK_HILL,)).fetchone()[0],
          "2008-11-18", results)
    check("oldest open Class C issue date",
          db.execute("SELECT MIN(novissueddate) FROM v WHERE buildingid=? AND violationstatus='Open' "
                     "AND class='C' AND novissueddate IS NOT NULL", (PARK_HILL,)).fetchone()[0],
          "2018-11-07", results)
    check("earliest inspection date",
          db.execute("SELECT MIN(inspectiondate) FROM v WHERE buildingid=?", (PARK_HILL,)).fetchone()[0],
          "1989-08-09", results)
    check("latest inspection date",
          db.execute("SELECT MAX(inspectiondate) FROM v WHERE buildingid=?", (PARK_HILL,)).fetchone()[0],
          "2026-11-17", results)
    check("violation 19398223 present as open Class C on 2026-11-17",
          db.execute("SELECT class || '|' || violationstatus || '|' || inspectiondate FROM v WHERE violationid=19398223"
                     ).fetchone()[0],
          "C|Open|2026-11-17", results)

    print("\nAge-dependent figures (INFO only; re-derived against snapshot date, not Dec 1)")
    older_c = db.execute(
        "SELECT COUNT(*) FROM v WHERE buildingid=? AND violationstatus='Open' AND class='C' "
        "AND novissueddate IS NOT NULL AND julianday(?) - julianday(novissueddate) > 365",
        (PARK_HILL, snap)).fetchone()[0]
    older_c_dates = db.execute(
        "SELECT COUNT(DISTINCT inspectiondate) FROM v WHERE buildingid=? AND violationstatus='Open' AND class='C' "
        "AND novissueddate IS NOT NULL AND julianday(?) - julianday(novissueddate) > 365",
        (PARK_HILL, snap)).fetchone()[0]
    recent_dates = db.execute(
        "SELECT COUNT(DISTINCT inspectiondate) FROM v WHERE buildingid=? AND class IN ('B','C') "
        "AND inspectiondate IS NOT NULL AND julianday(?) - julianday(inspectiondate) BETWEEN 0 AND 365",
        (PARK_HILL, snap)).fetchone()[0]
    recent_findings = db.execute(
        "SELECT COUNT(*) FROM v WHERE buildingid=? AND class IN ('B','C') "
        "AND inspectiondate IS NOT NULL AND julianday(?) - julianday(inspectiondate) BETWEEN 0 AND 365",
        (PARK_HILL, snap)).fetchone()[0]
    info("open Class C issued >365 days before snapshot", older_c, "prototype reported 70 against Dec 1")
    info("distinct dates among those older open Class C", older_c_dates, "prototype reported 21")
    info("recent B/C finding dates (inclusive BETWEEN 0 AND 365)", recent_dates, "prototype reported 50 against Dec 1")
    info("recent B/C findings regardless of status", recent_findings, "prototype reported 428 against Dec 1")

    print("\nAdditional benchmark buildings")
    for building_id, total, open_n, dates in (
        (769127, 2707, 454, 343),
        (769123, 2530, 117, 335),
    ):
        check(f"{building_id} total",
              db.execute("SELECT COUNT(*) FROM v WHERE buildingid=?", (building_id,)).fetchone()[0],
              total, results)
        check(f"{building_id} open",
              db.execute("SELECT COUNT(*) FROM v WHERE buildingid=? AND violationstatus='Open'",
                         (building_id,)).fetchone()[0],
              open_n, results)
        check(f"{building_id} distinct inspection dates",
              db.execute("SELECT COUNT(DISTINCT inspectiondate) FROM v WHERE buildingid=?",
                         (building_id,)).fetchone()[0],
              dates, results)

    passed = sum(1 for r in results if r["pass"])
    failed = [r for r in results if not r["pass"]]
    summary = {
        "snapshot_date": snap,
        "checks": results,
        "passed": passed,
        "failed": len(failed),
        "age_dependent_info": {
            "open_class_c_issued_over_365_days_before_snapshot": older_c,
            "distinct_dates_among_those": older_c_dates,
            "recent_bc_finding_dates_inclusive_0_365": recent_dates,
            "recent_bc_findings": recent_findings,
            "note": "Prototype used preparation date 2026-12-01; these use snapshot date 2026-11-30.",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"\n{passed}/{len(results)} checks passed. Wrote {args.output}")
    if failed:
        print("FAILED:")
        for r in failed:
            print(f"  - {r['name']}: expected {r['expected']}, got {r['got']}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
