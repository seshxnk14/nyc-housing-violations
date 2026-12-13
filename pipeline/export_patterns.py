"""Export five-year open-record concentration without rebuilding existing exports.

Run from the repository root: python3 -m pipeline.export_patterns
"""
import argparse
import gzip
import json
import os
import sqlite3
import tempfile
from pathlib import Path

from .config import ROOT, STAGED_DB


def build(db, buildings, snapshot):
    """Aggregate daily counts; for tied maxima retain the earliest date and tie count."""
    cutoff = f"{int(snapshot[:4]) - 5:04d}{snapshot[4:]}"
    ids = {int(b): i for i, b in enumerate(buildings['id'])}
    families = {'open_c_5y': {}, 'open_bc_5y': {}}
    sql = """
        SELECT buildingid, inspectiondate, SUM(class='C'), COUNT(*)
        FROM v WHERE violationstatus='Open' AND class IN ('B','C')
          AND inspectiondate > ? AND inspectiondate <= ?
        GROUP BY buildingid, inspectiondate ORDER BY buildingid, inspectiondate
    """
    for bid, day, c, bc in db.execute(sql, (cutoff, snapshot)):
        if bid not in ids:
            continue
        for key, n in (('open_c_5y', c), ('open_bc_5y', bc)):
            if not n:
                continue
            # [total, contributing dates, peak count, earliest peak, number of tied peaks]
            row = families[key].setdefault(bid, [0, 0, 0, None, 0])
            row[0] += n
            row[1] += 1
            if n > row[2]:
                row[2:] = [n, day, 1]
            elif n == row[2]:
                row[4] += 1
    for key, rows in families.items():
        for bid, i in ids.items():
            got = rows[bid][0] if bid in rows else 0
            if got != buildings[key][i]:
                raise ValueError(f"{key}: building {bid}: reconstructed {got}, exported {buildings[key][i]}")
    return dict(version=1, snapshot=snapshot, families=families)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=STAGED_DB)
    parser.add_argument('--data', type=Path, default=ROOT / 'site' / 'data')
    args = parser.parse_args()
    meta = json.loads((args.data / 'meta.json').read_text())
    with gzip.open(args.data / 'buildings.json.gz', 'rt') as file:
        buildings = json.load(file)
    with sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True) as db:
        snapshot, = db.execute("SELECT value FROM meta WHERE key='snapshot_date'").fetchone()
        if snapshot != meta['snapshot_date']:
            raise ValueError("SQLite and site snapshots differ")
        payload = build(db, buildings, snapshot)
    target = args.data / 'patterns_5y.json.gz'
    with tempfile.NamedTemporaryFile(dir=args.data, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with gzip.open(temp, 'wt', encoding='utf-8') as file:
            json.dump(payload, file, separators=(',', ':'))
        temp.chmod(0o644)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Verified both count families for {len(buildings['id']):,} buildings. Wrote {target}")


if __name__ == '__main__':
    main()
