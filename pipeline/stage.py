"""Stage the raw download into a local SQLite database.

Usage (from the repository root):

    python3 -m pipeline.stage \
        --violations ../hpd_violations_download \
        --buildings ~/Downloads/Buildings_Subject_to_HPD_Jurisdiction_20261130.csv

What it does:

* Reads every ``batch_*.jsonl.gz`` file without modifying it and records its
  SHA-256, so the exact inputs behind any result can be identified later.
* Keeps all 41 published fields. Narrow, typed columns go to table ``v``;
  addresses and notice descriptions go to ``vtext`` (same ``id``), so
  analytical scans do not drag long text along.
* Stores dates as ISO ``YYYY-MM-DD`` text. Any value that is not a plain
  midnight timestamp, or cannot be converted, is logged in ``anomalies`` with
  its original text instead of being silently dropped.
* Reconciles row counts against the batch filenames, each borough's
  ``summary.json`` and the download manifest, and stops on any mismatch.
* Builds the database under a temporary name and swaps it in only on success.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sqlite3
import time
from datetime import date, datetime, timezone
from multiprocessing import Pool
from pathlib import Path

from . import config

MIDNIGHT_SUFFIX = "T00:00:00.000"
KNOWN_FIELDS = set(config.ALL_SOURCE_FIELDS)
INTEGER_SET = set(config.INTEGER_FIELDS)
DATE_SET = set(config.DATE_FIELDS)
REAL_SET = set(config.REAL_FIELDS)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def convert(field: str, raw, anomalies: list, violation_id) -> object:
    """Convert one raw value to its staged type; log anything unexpected."""
    if raw is None or raw == "":
        return None
    if field in DATE_SET:
        try:
            date.fromisoformat(raw[:10])
        except (ValueError, TypeError):
            anomalies.append((violation_id, field, str(raw)))
            return None
        if raw[10:] != MIDNIGHT_SUFFIX:
            anomalies.append((violation_id, field, str(raw)))
        return raw[:10]
    if field in INTEGER_SET:
        try:
            return int(raw)
        except (ValueError, TypeError):
            anomalies.append((violation_id, field, str(raw)))
            return None
    if field in REAL_SET:
        try:
            return float(raw)
        except (ValueError, TypeError):
            anomalies.append((violation_id, field, str(raw)))
            return None
    return raw


def parse_batch(path_text: str):
    """Worker: parse one compressed batch into rows for ``v`` and ``vtext``."""
    path = Path(path_text)
    facts, texts, anomalies, unexpected = [], [], [], {}
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            violation_id = record.get("violationid")
            for key in record:
                if key not in KNOWN_FIELDS:
                    unexpected[key] = unexpected.get(key, 0) + 1
            facts.append(
                tuple(
                    convert(name, record.get(name), anomalies, violation_id)
                    for name in config.FACT_FIELDS
                )
            )
            texts.append(tuple(record.get(name) or None for name in config.LONG_TEXT_FIELDS))
    return path_text, sha256_of(path), path.stat().st_size, facts, texts, anomalies, unexpected


def create_schema(db: sqlite3.Connection) -> None:
    def column(name: str) -> str:
        if name in INTEGER_SET:
            return f"{name} INTEGER"
        if name in REAL_SET:
            return f"{name} REAL"
        return f"{name} TEXT"

    db.execute(
        "CREATE TABLE v (id INTEGER PRIMARY KEY, "
        + ", ".join(column(n) for n in config.FACT_FIELDS)
        + ", src INTEGER)"
    )
    db.execute(
        "CREATE TABLE vtext (id INTEGER PRIMARY KEY, "
        + ", ".join(f"{n} TEXT" for n in config.LONG_TEXT_FIELDS)
        + ")"
    )
    db.execute(
        "CREATE TABLE files (src INTEGER PRIMARY KEY, path TEXT, borough_dir TEXT, "
        "rows INTEGER, bytes INTEGER, sha256 TEXT)"
    )
    db.execute("CREATE TABLE anomalies (violationid TEXT, field TEXT, raw TEXT)")
    db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    db.execute(
        "CREATE TABLE buildings ("
        + ", ".join(
            f"{n} INTEGER" + (" PRIMARY KEY" if n == "buildingid" else "")
            for n in config.BUILDING_INTEGER_FIELDS
        )
        + ", "
        + ", ".join(f"{n} TEXT" for n in config.BUILDING_TEXT_FIELDS)
        + ")"
    )


def stage_violations(db: sqlite3.Connection, root: Path, workers: int) -> dict:
    files = sorted(root.glob("*/batch_*.jsonl.gz"))
    if not files:
        raise SystemExit(f"No batch_*.jsonl.gz files under {root}")
    fact_sql = "INSERT INTO v VALUES (" + ",".join("?" * (len(config.FACT_FIELDS) + 2)) + ")"
    text_sql = "INSERT INTO vtext VALUES (" + ",".join("?" * (len(config.LONG_TEXT_FIELDS) + 1)) + ")"
    next_id, by_dir, unexpected_total, problems = 1, {}, {}, []
    with Pool(workers) as pool:
        # Results arrive in file order, so staged ids are deterministic across rebuilds.
        # Parsing is faster than inserting, so files are handed out one window at a
        # time; otherwise finished batches pile up in memory.
        names = [str(f) for f in files]
        windows = (names[i:i + workers] for i in range(0, len(names), workers))
        results = (result for window in windows for result in pool.map(parse_batch, window))
        for src, (path_text, digest, size, facts, texts, anomalies, unexpected) in enumerate(results, 1):
            path = Path(path_text)
            ids = range(next_id, next_id + len(facts))
            db.executemany(fact_sql, ((i, *row, src) for i, row in zip(ids, facts)))
            db.executemany(text_sql, ((i, *row) for i, row in zip(ids, texts)))
            db.executemany("INSERT INTO anomalies VALUES (?,?,?)", anomalies)
            db.execute(
                "INSERT INTO files VALUES (?,?,?,?,?,?)",
                (src, f"{path.parent.name}/{path.name}", path.parent.name, len(facts), size, digest),
            )
            next_id += len(facts)
            by_dir[path.parent.name] = by_dir.get(path.parent.name, 0) + len(facts)
            for key, count in unexpected.items():
                unexpected_total[key] = unexpected_total.get(key, 0) + count
            named = int(path.name.split("_")[2].split(".")[0])
            if named != len(facts):
                problems.append(f"{path.name}: filename says {named}, file holds {len(facts)}")
            if src % 25 == 0 or src == len(files):
                print(f"  {src}/{len(files)} batches, {next_id - 1:,} records", flush=True)

    # Reconcile against the downloader's own bookkeeping.
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    for directory, rows in sorted(by_dir.items()):
        boro = directory.split("_")[0]
        summary = json.loads((root / directory / "summary.json").read_text(encoding="utf-8"))
        expected = manifest["expected_rows_by_borough"].get(boro)
        if summary["downloaded_rows"] != rows:
            problems.append(f"{directory}: summary.json {summary['downloaded_rows']} vs staged {rows}")
        if expected != rows:
            problems.append(f"{directory}: manifest {expected} vs staged {rows}")
    if problems:
        raise SystemExit("Row-count reconciliation failed:\n  " + "\n  ".join(problems))
    return {
        "batches": len(files),
        "rows": next_id - 1,
        "rows_by_directory": by_dir,
        "unexpected_fields": unexpected_total,
        "download_manifest": manifest,
    }


def stage_buildings(db: sqlite3.Connection, path: Path) -> dict:
    integer_fields = set(config.BUILDING_INTEGER_FIELDS)
    rows, bad = [], 0
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        header = [name.lower() for name in reader.fieldnames]
        missing = sorted(set(config.BUILDING_FIELDS) - set(header))
        if missing:
            raise SystemExit(f"Building file is missing columns: {missing}")
        for record in reader:
            record = {k.lower(): v for k, v in record.items()}
            row = []
            for name in config.BUILDING_FIELDS:
                value = record[name].strip()
                if value == "":
                    row.append(None)
                elif name in integer_fields:
                    try:
                        row.append(int(value))
                    except ValueError:
                        bad += 1
                        row.append(None)
                else:
                    row.append(value)
            rows.append(tuple(row))
    db.executemany(
        "INSERT INTO buildings (" + ",".join(config.BUILDING_FIELDS) + ") VALUES ("
        + ",".join("?" * len(config.BUILDING_FIELDS)) + ")",
        rows,
    )
    return {
        "file": path.name,
        "rows": len(rows),
        "bytes": path.stat().st_size,
        "sha256": sha256_of(path),
        "unparseable_integers": bad,
        "extra_columns": sorted(set(header) - set(config.BUILDING_FIELDS)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--violations", type=Path, default=config.DEFAULT_VIOLATIONS_DIR)
    parser.add_argument("--buildings", type=Path, default=config.DEFAULT_BUILDINGS_CSV)
    parser.add_argument("--output", type=Path, default=config.STAGED_DB)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    violations = args.violations.expanduser().resolve()
    buildings = args.buildings.expanduser().resolve()

    started = time.monotonic()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_name(args.output.name + ".building")
    temporary.unlink(missing_ok=True)
    db = sqlite3.connect(temporary)
    db.execute("PRAGMA journal_mode=OFF")
    db.execute("PRAGMA synchronous=OFF")
    db.execute("PRAGMA cache_size=-1000000")
    create_schema(db)

    snapshot = config.snapshot_date(violations)
    print(f"Snapshot date {snapshot}; staging violations from {violations}", flush=True)
    violation_summary = stage_violations(db, violations, args.workers)
    parsed = time.monotonic()
    print(f"Staging buildings from {buildings}", flush=True)
    building_summary = stage_buildings(db, buildings)

    print("Indexing...", flush=True)
    db.execute("CREATE INDEX v_violationid ON v(violationid)")
    db.execute("CREATE INDEX v_building ON v(buildingid, inspectiondate)")
    db.execute("ANALYZE")
    indexed = time.monotonic()

    summary = {
        "snapshot_date": snapshot,
        "coverage_base_date": config.COVERAGE_BASE_DATE,
        "staged_utc": datetime.now(timezone.utc).isoformat(),
        "violations": violation_summary,
        "buildings": building_summary,
        "anomalies_logged": db.execute("SELECT COUNT(*) FROM anomalies").fetchone()[0],
        "seconds": {
            "parse_and_insert": round(parsed - started, 1),
            "buildings_and_indexes": round(indexed - parsed, 1),
        },
    }
    db.executemany(
        "INSERT INTO meta VALUES (?,?)",
        [("snapshot_date", snapshot), ("coverage_base_date", config.COVERAGE_BASE_DATE),
         ("summary", json.dumps(summary))],
    )
    db.commit()
    db.close()
    temporary.replace(args.output)

    summary["database_bytes"] = args.output.stat().st_size
    summary["files"] = [
        dict(zip(("path", "rows", "bytes", "sha256"), row))
        for row in sqlite3.connect(args.output).execute("SELECT path, rows, bytes, sha256 FROM files ORDER BY src")
    ]
    config.RAW_MANIFEST.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    printable = {k: v for k, v in summary.items() if k != "files"}
    printable["violations"] = {k: v for k, v in violation_summary.items() if k != "download_manifest"}
    print(json.dumps(printable, indent=1))


if __name__ == "__main__":
    main()
