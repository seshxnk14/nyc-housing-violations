"""Export compact browser-ready files for the static GitHub Pages dashboard.

Usage (from the repository root, after staging):

    python3 -m pipeline.export_site
    python3 -m pipeline.export_site --notices   # also write gzipped notice shards

Writes into ``site/data/``. The site itself is static HTML/CSS/JS with no API.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

from . import config
from .explore import ELIGIBLE, assign_nta, half_open_years, load_buildings

SITE = config.ROOT / "site"
DATA = SITE / "data"
SHARDS = 4096


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.execute("PRAGMA cache_size=-2000000")
    return db


def round_coords(coords):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], 5), round(coords[1], 5)]
    return [round_coords(c) for c in coords]


def load_nta_lookup(reference_dir: Path) -> tuple[dict, dict]:
    """name -> code, code -> {name, boro}."""
    geo = json.loads((reference_dir / "nta2020.geojson").read_text(encoding="utf-8"))
    name_to_code, code_meta = {}, {}
    for feature in geo["features"]:
        props = feature["properties"]
        code, name = props["nta2020"], props["ntaname"]
        name_to_code[name] = code
        name_to_code[name[:50]] = code  # violation file truncates names
        code_meta[code] = {"name": name, "boro": props["boroname"]}
    return name_to_code, code_meta, geo


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def write_gzip_json(path: Path, obj) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    with gzip.open(path, "wb", compresslevel=6) as handle:
        handle.write(raw)
    return len(raw)


def export_meta(buildings: list[dict], snapshot: str, out: Path) -> dict:
    city_units = sum(b["units"] for b in buildings)
    city_open_c_5y = sum(b["open_c_5y"] for b in buildings)
    city_open_c = sum(b["open_c"] for b in buildings)
    city_open_bc_5y = sum(b["open_bc_5y"] for b in buildings)
    meta = {
        "title": "Which NYC Rental Buildings Need Another Inspection?",
        "subtitle": "NYC Housing Violation Histories",
        "snapshot_date": snapshot,
        "coverage_base_date": config.COVERAGE_BASE_DATE,
        "eligible": {
            "definition": "Active HPD buildings with life cycle Building and 3+ apartments (legalclassa)",
            "buildings": len(buildings),
            "apartments": city_units,
        },
        "measures": {
            "open_c_5y": "Currently open Class C records inspected in the last 5 years (half-open window ending on the snapshot date)",
            "rate_c_5y": "100 × open_c_5y / apartments. Not the share of apartments affected.",
            "open": "Administrative status in this snapshot, not proof of an unrepaired condition.",
        },
        "city": {
            "open_c_5y": city_open_c_5y,
            "open_c": city_open_c,
            "open_bc_5y": city_open_bc_5y,
            "rate_c_5y": round(100 * city_open_c_5y / city_units, 2),
            "rate_c": round(100 * city_open_c / city_units, 2),
            "rate_bc_5y": round(100 * city_open_bc_5y / city_units, 2),
        },
        "guards": {
            "rate_ranking_min_apartments": 20,
            "notice_shards": SHARDS,
        },
        "boroughs": {str(k): v for k, v in config.BOROUGHS.items()},
    }
    write_json(out / "meta.json", meta)
    return meta


def export_nta(buildings: list[dict], name_to_code: dict, code_meta: dict, geo: dict, out: Path) -> None:
    agg = defaultdict(lambda: {"units": 0, "buildings": 0, "open_c_5y": 0, "open_c": 0,
                               "open_bc_5y": 0, "with_open_c_5y": 0})
    unmatched = 0
    for b in buildings:
        code = name_to_code.get(b["nta"] or "")
        if not code:
            unmatched += 1
            code = "_unassigned"
        a = agg[code]
        a["units"] += b["units"]
        a["buildings"] += 1
        a["open_c_5y"] += b["open_c_5y"]
        a["open_c"] += b["open_c"]
        a["open_bc_5y"] += b["open_bc_5y"]
        a["with_open_c_5y"] += 1 if b["open_c_5y"] else 0

    measures = {}
    for code, a in agg.items():
        measures[code] = {
            "name": code_meta.get(code, {}).get("name", "(unassigned)"),
            "boro": code_meta.get(code, {}).get("boro", ""),
            "buildings": a["buildings"],
            "apartments": a["units"],
            "open_c_5y": a["open_c_5y"],
            "open_c": a["open_c"],
            "open_bc_5y": a["open_bc_5y"],
            "rate_c_5y": round(100 * a["open_c_5y"] / a["units"], 2) if a["units"] else None,
            "rate_c": round(100 * a["open_c"] / a["units"], 2) if a["units"] else None,
            "rate_bc_5y": round(100 * a["open_bc_5y"] / a["units"], 2) if a["units"] else None,
            "buildings_with_open_c_5y": a["with_open_c_5y"],
        }

    features = []
    for feature in geo["features"]:
        code = feature["properties"]["nta2020"]
        m = measures.get(code)
        if not m:
            # Eligible stock can be zero in parks/airports; still draw the shape as missing.
            m = {"name": feature["properties"]["ntaname"], "boro": feature["properties"]["boroname"],
                 "buildings": 0, "apartments": 0, "open_c_5y": 0, "open_c": 0, "open_bc_5y": 0,
                 "rate_c_5y": None, "rate_c": None, "rate_bc_5y": None, "buildings_with_open_c_5y": 0}
        features.append({
            "type": "Feature",
            "properties": {"id": code, **m},
            "geometry": {
                "type": feature["geometry"]["type"],
                "coordinates": round_coords(feature["geometry"]["coordinates"]),
            },
        })
    collection = {"type": "FeatureCollection", "features": features,
                  "unassigned_eligible_buildings": unmatched}
    raw = write_gzip_json(out / "nta.geojson.gz", collection)
    write_json(out / "nta_measures.json", measures)
    print(f"  nta geometry {raw/1e6:.2f} MB raw → { (out/'nta.geojson.gz').stat().st_size/1e3:.0f} KB gzip; "
          f"{unmatched} eligible buildings unassigned")


def export_buildings(buildings: list[dict], name_to_code: dict, out: Path) -> None:
    # Sort for deterministic output and slightly better compression.
    buildings = sorted(buildings, key=lambda b: (b["boro"], b["id"]))
    nta_codes = []
    for b in buildings:
        nta_codes.append(name_to_code.get(b["nta"] or "", ""))
    payload = {
        "fields": [
            "id", "boro", "units", "nycha", "open_c_5y", "open_c", "open_bc_5y", "open_bc",
            "dates_bc_since_base", "dates_bc_5y", "recent_bc", "nta", "lat", "lon", "address",
        ],
        "id": [b["id"] for b in buildings],
        "boro": [b["boro"] for b in buildings],
        "units": [b["units"] for b in buildings],
        "nycha": [1 if b["nycha"] else 0 for b in buildings],
        "open_c_5y": [b["open_c_5y"] for b in buildings],
        "open_c": [b["open_c"] for b in buildings],
        "open_bc_5y": [b["open_bc_5y"] for b in buildings],
        "open_bc": [b["open_bc"] for b in buildings],
        "dates_bc_since_base": [b["dates_bc_since_base"] for b in buildings],
        "dates_bc_5y": [b["dates_bc_5y"] for b in buildings],
        "recent_bc": [b["recent_bc"] for b in buildings],
        "nta": nta_codes,
        "lat": [None if b["lat"] is None else round(float(b["lat"]), 5) for b in buildings],
        "lon": [None if b["lon"] is None else round(float(b["lon"]), 5) for b in buildings],
        "address": [b["address"] for b in buildings],
    }
    raw = write_gzip_json(out / "buildings.json.gz", payload)
    print(f"  buildings {len(buildings):,} · {raw/1e6:.2f} MB raw → {(out/'buildings.json.gz').stat().st_size/1e6:.2f} MB gzip")


def export_boroughs(buildings: list[dict], out: Path) -> None:
    rows = []
    for code, name in config.BOROUGHS.items():
        group = [b for b in buildings if b["boro"] == code]
        units = sum(b["units"] for b in group)
        rows.append({
            "boro": code, "name": name, "buildings": len(group), "apartments": units,
            "open_c_5y": sum(b["open_c_5y"] for b in group),
            "open_c": sum(b["open_c"] for b in group),
            "open_bc_5y": sum(b["open_bc_5y"] for b in group),
            "rate_c_5y": round(100 * sum(b["open_c_5y"] for b in group) / units, 2),
            "rate_c": round(100 * sum(b["open_c"] for b in group) / units, 2),
        })
    write_json(out / "boroughs.json", rows)


def export_timeline_index(db: sqlite3.Connection, buildings: list[dict], snapshot: str, out: Path) -> None:
    """Per-building monthly timeline since the base date for selected buildings is too large;

    Instead export a compact index of peak concentration for buildings with material backlog,
    and let the client request notices (which include dates) for the full timeline.
    For first paint of the detail view without notices, export timelines for the top backlogs.
    """
    top = sorted(buildings, key=lambda b: -b["open_c_5y"])[:2000]
    ids = [b["id"] for b in top]
    placeholders = ",".join("?" * len(ids))
    rows = db.execute(
        f"""
        SELECT buildingid, inspectiondate, class, COUNT(*), SUM(violationstatus='Open')
        FROM v
        WHERE buildingid IN ({placeholders})
          AND inspectiondate >= ?
          AND inspectiondate <= ?
        GROUP BY 1, 2, 3
        ORDER BY 1, 2
        """,
        (*ids, config.COVERAGE_BASE_DATE, snapshot),
    ).fetchall()
    timelines = defaultdict(list)
    for building_id, day, cls, n, open_n in rows:
        timelines[building_id].append([day, cls, n, open_n])
    raw = write_gzip_json(out / "timelines_top.json.gz", timelines)
    print(f"  timelines for top {len(ids):,} buildings · {raw/1e6:.2f} MB raw → "
          f"{(out/'timelines_top.json.gz').stat().st_size/1e6:.2f} MB gzip")


def export_notices(db: sqlite3.Connection, out: Path) -> None:
    """Shard all notices by buildingid % SHARDS. Large; run with --notices."""
    shard_dir = out / "notices"
    if shard_dir.exists():
        for path in shard_dir.glob("*.json.gz"):
            path.unlink()
    shard_dir.mkdir(parents=True, exist_ok=True)
    buffers = [defaultdict(list) for _ in range(SHARDS)]
    print("  streaming notices into shards...", flush=True)
    cur = db.execute(
        """
        SELECT v.buildingid, v.violationid, v.class, v.inspectiondate, v.violationstatus,
               v.currentstatus, v.currentstatusdate, COALESCE(v.novtype,''), COALESCE(v.ordernumber,''),
               COALESCE(v.apartment,''), COALESCE(v.story,''), v.novissueddate,
               COALESCE(t.novdescription,'')
        FROM v JOIN vtext t ON t.id = v.id
        """
    )
    n = 0
    while True:
        batch = cur.fetchmany(50_000)
        if not batch:
            break
        for building_id, violation_id, cls, inspected, status, current, status_date, novtype, order, apt, story, issued, desc in batch:
            buffers[building_id % SHARDS][building_id].append([
                violation_id, cls, inspected, 1 if status == "Open" else 0,
                current, status_date, novtype, order, apt, story, issued, desc,
            ])
            n += 1
        if n % 2_000_000 == 0:
            print(f"    {n:,}", flush=True)
    total_gz = 0
    for i, groups in enumerate(buffers):
        path = shard_dir / f"{i:04d}.json.gz"
        payload = {str(k): v for k, v in groups.items()}
        raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        with gzip.open(path, "wb", compresslevel=6) as handle:
            handle.write(raw)
        total_gz += path.stat().st_size
    write_json(out / "notice_fields.json", {
        "fields": ["violationid", "class", "inspectiondate", "open", "currentstatus",
                   "currentstatusdate", "novtype", "ordernumber", "apartment", "story",
                   "novissueddate", "novdescription"],
        "shards": SHARDS,
    })
    print(f"  notices {n:,} into {SHARDS} shards · {total_gz/1e6:.1f} MB gzip total")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=config.STAGED_DB)
    parser.add_argument("--output", type=Path, default=DATA)
    parser.add_argument("--notices", action="store_true", help="export all notice shards (large)")
    args = parser.parse_args()
    started = time.monotonic()
    db = connect(args.database)
    snapshot = db.execute("SELECT value FROM meta WHERE key='snapshot_date'").fetchone()[0]
    print("Loading buildings...", flush=True)
    buildings = load_buildings(db, snapshot)
    assign_nta(buildings, config.REFERENCE_DIR)
    name_to_code, code_meta, geo = load_nta_lookup(config.REFERENCE_DIR)

    args.output.mkdir(parents=True, exist_ok=True)
    print("meta...", flush=True)
    export_meta(buildings, snapshot, args.output)
    print("boroughs...", flush=True)
    export_boroughs(buildings, args.output)
    print("nta...", flush=True)
    export_nta(buildings, name_to_code, code_meta, geo, args.output)
    print("buildings...", flush=True)
    export_buildings(buildings, name_to_code, args.output)
    print("timelines...", flush=True)
    export_timeline_index(db, buildings, snapshot, args.output)
    if args.notices:
        print("notices...", flush=True)
        export_notices(db, args.output)
    else:
        print("  skipping notice shards (pass --notices to build them)")
    print(f"Done in {time.monotonic()-started:.1f}s → {args.output}")


if __name__ == "__main__":
    main()
