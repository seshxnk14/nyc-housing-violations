"""Exploratory analysis under the locked methodological decisions.

Usage (from the repository root, after staging):

    python3 -m pipeline.explore

Writes charts and tables under ``reports/eda/``. Does not invent findings:
every claim in FINDINGS.md must appear as a computed row or chart here.
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from . import config

OUT = config.ROOT / "reports" / "eda"
ELIGIBLE = "b.recordstatus='Active' AND b.lifecycle='Building' AND b.legalclassa>=3"
BORO = config.BOROUGHS


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.execute("PRAGMA cache_size=-2000000")
    db.execute("PRAGMA temp_store=MEMORY")
    return db


def half_open_years(snapshot: str, years: int) -> str:
    return f"date('{snapshot}', '-{years} years')"


def load_buildings(db: sqlite3.Connection, snapshot: str) -> list[dict]:
    """One row per eligible building with the measures the dashboard will need."""
    lower5 = half_open_years(snapshot, 5)
    lower1 = half_open_years(snapshot, 1)
    rows = db.execute(
        f"""
        WITH agg AS (
          SELECT buildingid,
            COUNT(*) total,
            SUM(violationstatus='Open') open_all,
            SUM(violationstatus='Open' AND class='C') open_c,
            SUM(violationstatus='Open' AND class IN ('B','C')) open_bc,
            SUM(violationstatus='Open' AND class='C' AND inspectiondate > {lower5}
                AND inspectiondate <= '{snapshot}') open_c_5y,
            SUM(violationstatus='Open' AND class IN ('B','C') AND inspectiondate > {lower5}
                AND inspectiondate <= '{snapshot}') open_bc_5y,
            SUM(class IN ('B','C') AND inspectiondate > {lower1}
                AND inspectiondate <= '{snapshot}') recent_bc,
            COUNT(DISTINCT CASE WHEN class IN ('B','C') AND inspectiondate >= '{config.COVERAGE_BASE_DATE}'
                 THEN inspectiondate END) dates_bc_since_base,
            COUNT(DISTINCT CASE WHEN class IN ('B','C') AND inspectiondate > {lower5}
                 AND inspectiondate <= '{snapshot}' THEN inspectiondate END) dates_bc_5y,
            MAX(nta) nta,
            MAX(latitude) lat, MAX(longitude) lon
          FROM v GROUP BY buildingid
        )
        SELECT b.buildingid, b.boroid, b.housenumber || ' ' || b.streetname, b.legalclassa,
               b.managementprogram='NYCHA', b.communityboard, b.censustract,
               COALESCE(a.total,0), COALESCE(a.open_all,0), COALESCE(a.open_c,0),
               COALESCE(a.open_bc,0), COALESCE(a.open_c_5y,0), COALESCE(a.open_bc_5y,0),
               COALESCE(a.recent_bc,0), COALESCE(a.dates_bc_since_base,0),
               COALESCE(a.dates_bc_5y,0), a.nta, a.lat, a.lon
        FROM buildings b
        LEFT JOIN agg a USING (buildingid)
        WHERE {ELIGIBLE}
        """
    ).fetchall()
    keys = ("id", "boro", "address", "units", "nycha", "cd", "tract", "total", "open_all",
            "open_c", "open_bc", "open_c_5y", "open_bc_5y", "recent_bc", "dates_bc_since_base",
            "dates_bc_5y", "nta", "lat", "lon")
    buildings = [dict(zip(keys, r)) for r in rows]
    for b in buildings:
        b["rate_c_5y"] = 100.0 * b["open_c_5y"] / b["units"]
        b["rate_c"] = 100.0 * b["open_c"] / b["units"]
        b["rate_bc_5y"] = 100.0 * b["open_bc_5y"] / b["units"]
    return buildings


def assign_nta(buildings: list[dict], reference_dir: Path) -> None:
    """Fill missing neighborhood from the building-file tract when unique."""
    with (reference_dir / "tract2020_to_nta2020.csv").open(encoding="utf-8", newline="") as handle:
        tracts = {(int(r["borocode"]), r["ct2020"]): r["ntaname"] for r in csv.DictReader(handle)}

    def readings(tract: str | None) -> list[str]:
        text = (tract or "").strip()
        if not text.isdigit() or len(text) > 6:
            return []
        out = [text.zfill(6)]
        if len(text) <= 4:
            out.append((text + "00").zfill(6))
        return out

    filled = 0
    for b in buildings:
        if b["nta"]:
            b["nta_source"] = "violations"
            continue
        names = {tracts[(b["boro"], r)] for r in readings(b["tract"]) if (b["boro"], r) in tracts}
        if len(names) == 1:
            b["nta"] = next(iter(names))
            b["nta_source"] = "building_tract"
            filled += 1
        else:
            b["nta_source"] = "missing"
    return filled


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def style():
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#333333",
        "axes.labelcolor": "#111111",
        "xtick.color": "#111111",
        "ytick.color": "#111111",
        "text.color": "#111111",
        "font.size": 11,
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "figure.dpi": 140,
    })


def chart_borough(buildings: list[dict], out: Path) -> dict:
    """Absolute open Class C (5y) vs rate per 100 apartments, by borough."""
    rows = []
    for code, name in BORO.items():
        group = [b for b in buildings if b["boro"] == code]
        units = sum(b["units"] for b in group)
        open_c_5y = sum(b["open_c_5y"] for b in group)
        open_c = sum(b["open_c"] for b in group)
        rows.append({
            "borough": name, "buildings": len(group), "apartments": units,
            "open_c": open_c, "open_c_5y": open_c_5y,
            "open_c_per_100": round(100 * open_c / units, 2),
            "open_c_5y_per_100": round(100 * open_c_5y / units, 2),
            "share_of_city_open_c_5y": None,
            "share_of_city_apartments": None,
        })
    city_open = sum(r["open_c_5y"] for r in rows)
    city_units = sum(r["apartments"] for r in rows)
    for r in rows:
        r["share_of_city_open_c_5y"] = round(100 * r["open_c_5y"] / city_open, 1)
        r["share_of_city_apartments"] = round(100 * r["apartments"] / city_units, 1)
        r["concentration_ratio"] = round(r["share_of_city_open_c_5y"] / r["share_of_city_apartments"], 2)

    write_csv(out / "tables" / "borough_comparison.csv", rows, list(rows[0]))

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    names = [r["borough"] for r in rows]
    axes[0].barh(names, [r["open_c_5y"] for r in rows], color="#1f4e5f")
    axes[0].set_xlabel("Open Class C records\n(inspected in last 5 years)")
    axes[0].set_title("Absolute backlog")
    axes[0].invert_yaxis()
    axes[1].barh(names, [r["open_c_5y_per_100"] for r in rows], color="#b35c1e")
    axes[1].set_xlabel("Per 100 apartments")
    axes[1].set_title("Normalized backlog")
    axes[1].invert_yaxis()
    fig.suptitle("Open Class C inspected in the last 5 years, eligible stock", y=1.02)
    fig.tight_layout()
    fig.savefig(out / "charts" / "01_borough_absolute_vs_rate.png", bbox_inches="tight")
    plt.close(fig)

    # Concentration: share of backlog vs share of stock
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    for r in rows:
        ax.scatter(r["share_of_city_apartments"], r["share_of_city_open_c_5y"],
                   s=120, color="#1f4e5f", zorder=3)
        ax.text(r["share_of_city_apartments"] + 0.4, r["share_of_city_open_c_5y"] + 0.3, r["borough"], fontsize=10)
    lim = max(max(r["share_of_city_apartments"] for r in rows),
              max(r["share_of_city_open_c_5y"] for r in rows)) + 5
    ax.plot([0, lim], [0, lim], "--", color="#888888", label="Equal share of stock and backlog")
    ax.set_xlabel("Share of eligible apartments (%)")
    ax.set_ylabel("Share of open Class C, last 5 years (%)")
    ax.set_title("Does a borough hold more backlog than housing stock?")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(out / "charts" / "02_borough_concentration.png", bbox_inches="tight")
    plt.close(fig)
    return {"boroughs": rows, "city_open_c_5y": city_open, "city_apartments": city_units}


def chart_normalization(buildings: list[dict], out: Path) -> dict:
    """How rankings change between count and rate."""
    pool20 = [b for b in buildings if b["units"] >= 20]
    by_count = sorted(pool20, key=lambda b: (-b["open_c_5y"], b["id"]))
    by_rate = sorted(pool20, key=lambda b: (-b["rate_c_5y"], b["id"]))
    rank_count = {b["id"]: i + 1 for i, b in enumerate(by_count)}
    rank_rate = {b["id"]: i + 1 for i, b in enumerate(by_rate)}

    top_count = by_count[:40]
    top_rate = by_rate[:40]
    overlap = len({b["id"] for b in top_count} & {b["id"] for b in top_rate})

    # Slope / bump: top 15 by count, show their rate rank
    fig, ax = plt.subplots(figsize=(8, 6))
    for i, b in enumerate(top_count[:15]):
        y1, y2 = i, rank_rate[b["id"]] - 1
        # Clamp display of very low rate ranks
        y2_plot = min(y2, 80)
        ax.plot([0, 1], [y1, y2_plot], color="#1f4e5f", alpha=0.7)
        ax.scatter([0], [y1], color="#1f4e5f", s=40, zorder=3)
        ax.scatter([1], [y2_plot], color="#b35c1e", s=40, zorder=3)
        label = b["address"][:28]
        ax.text(-0.03, y1, f"{i+1}. {label}", ha="right", va="center", fontsize=8)
        ax.text(1.03, y2_plot, f"rate rank {rank_rate[b['id']]} ({b['rate_c_5y']:.0f}/100)",
                ha="left", va="center", fontsize=8)
    ax.set_xlim(-0.8, 1.9)
    ax.set_ylim(16, -1)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Rank by count", "Rank by rate\n(≥20 apartments)"])
    ax.set_yticks([])
    ax.set_title("Top 15 by open Class C count (5y): where do they land on rate?")
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.subplots_adjust(left=0.35, right=0.72)
    fig.savefig(out / "charts" / "03_rank_change_count_to_rate.png", bbox_inches="tight")
    plt.close(fig)

    # Scatter count vs rate for ≥20 apt buildings with any open C 5y
    sample = [b for b in pool20 if b["open_c_5y"] > 0]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter([b["open_c_5y"] for b in sample], [b["rate_c_5y"] for b in sample],
               s=10, alpha=0.35, color="#1f4e5f", edgecolors="none")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Open Class C, last 5 years (count)")
    ax.set_ylabel("Per 100 apartments")
    ax.set_title(f"Count vs rate · {len(sample):,} buildings with ≥20 apartments and open Class C (5y)")
    fig.tight_layout()
    fig.savefig(out / "charts" / "04_count_vs_rate_scatter.png", bbox_inches="tight")
    plt.close(fig)

    write_csv(out / "tables" / "top40_by_count_20plus.csv",
              [{**b, "rank_by_rate": rank_rate[b["id"]]} for b in top_count],
              ["id", "boro", "address", "units", "open_c_5y", "rate_c_5y", "rank_by_rate", "nta", "nycha"])
    write_csv(out / "tables" / "top40_by_rate_20plus.csv",
              [{**b, "rank_by_count": rank_count[b["id"]]} for b in top_rate],
              ["id", "boro", "address", "units", "open_c_5y", "rate_c_5y", "rank_by_count", "nta", "nycha"])

    # Buildings that are high on BOTH (in top 5% of each among ≥20 with any open c 5y)
    n = max(1, len(sample) // 20)
    high_count = {b["id"] for b in sorted(sample, key=lambda b: -b["open_c_5y"])[:n]}
    high_rate = {b["id"] for b in sorted(sample, key=lambda b: -b["rate_c_5y"])[:n]}
    both = high_count & high_rate
    both_rows = sorted((b for b in sample if b["id"] in both), key=lambda b: -b["open_c_5y"])
    write_csv(out / "tables" / "high_on_both_top5pct_20plus.csv", both_rows[:50],
              ["id", "boro", "address", "units", "open_c_5y", "rate_c_5y", "nta"])

    return {
        "buildings_20plus": len(pool20),
        "with_open_c_5y": len(sample),
        "top40_overlap": overlap,
        "top5pct_n": n,
        "high_on_both": len(both),
        "examples_both": [
            {"address": b["address"], "boro": BORO[b["boro"]], "units": b["units"],
             "open_c_5y": b["open_c_5y"], "rate": round(b["rate_c_5y"], 1)}
            for b in both_rows[:8]
        ],
    }


def chart_nta(buildings: list[dict], out: Path) -> dict:
    """Neighborhood rates and absolute totals over the eligible stock."""
    areas: dict = defaultdict(lambda: {"units": 0, "buildings": 0, "open_c_5y": 0, "open_c": 0,
                                       "with_records": 0, "boro": None, "missing": 0})
    for b in buildings:
        key = b["nta"] or "(unassigned)"
        a = areas[key]
        a["units"] += b["units"]
        a["buildings"] += 1
        a["open_c_5y"] += b["open_c_5y"]
        a["open_c"] += b["open_c"]
        a["with_records"] += 1 if b["total"] else 0
        a["boro"] = a["boro"] or b["boro"]
        if not b["nta"]:
            a["missing"] += 1

    rows = []
    for name, a in areas.items():
        rows.append({
            "nta": name,
            "borough": BORO.get(a["boro"], ""),
            "buildings": a["buildings"],
            "apartments": a["units"],
            "open_c_5y": a["open_c_5y"],
            "open_c_5y_per_100": round(100 * a["open_c_5y"] / a["units"], 2) if a["units"] else None,
            "open_c": a["open_c"],
            "open_c_per_100": round(100 * a["open_c"] / a["units"], 2) if a["units"] else None,
            "pct_buildings_with_any_record": round(100 * a["with_records"] / a["buildings"], 1),
        })
    rows.sort(key=lambda r: (-(r["open_c_5y_per_100"] or -1), -r["open_c_5y"]))
    # Stability: require enough apartments
    stable = [r for r in rows if r["nta"] != "(unassigned)" and r["apartments"] >= 2000]
    write_csv(out / "tables" / "nta_rates.csv", rows,
              ["nta", "borough", "buildings", "apartments", "open_c_5y", "open_c_5y_per_100",
               "open_c", "open_c_per_100", "pct_buildings_with_any_record"])

    top_rate = sorted(stable, key=lambda r: -r["open_c_5y_per_100"])[:15]
    top_count = sorted(stable, key=lambda r: -r["open_c_5y"])[:15]
    overlap = len({r["nta"] for r in top_rate} & {r["nta"] for r in top_count})

    fig, ax = plt.subplots(figsize=(8, 6))
    labels = [r["nta"][:32] for r in reversed(top_rate)]
    ax.barh(labels, [r["open_c_5y_per_100"] for r in reversed(top_rate)], color="#b35c1e")
    ax.set_xlabel("Open Class C (last 5 years) per 100 apartments")
    ax.set_title("Highest neighborhood rates · ≥2,000 eligible apartments")
    fig.tight_layout()
    fig.savefig(out / "charts" / "05_nta_top_rates.png", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 6))
    labels = [r["nta"][:32] for r in reversed(top_count)]
    ax.barh(labels, [r["open_c_5y"] for r in reversed(top_count)], color="#1f4e5f")
    ax.set_xlabel("Open Class C records (last 5 years)")
    ax.set_title("Largest neighborhood backlogs · ≥2,000 eligible apartments")
    fig.tight_layout()
    fig.savefig(out / "charts" / "06_nta_top_counts.png", bbox_inches="tight")
    plt.close(fig)

    # Citywide distribution of NTA rates
    rates = sorted(r["open_c_5y_per_100"] for r in stable)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(rates, bins=30, color="#1f4e5f", edgecolor="white")
    ax.axvline(sum(r["open_c_5y"] for r in stable) * 100 / sum(r["apartments"] for r in stable),
               color="#b35c1e", linestyle="--", label="City rate (eligible stock)")
    ax.set_xlabel("Open Class C (5y) per 100 apartments")
    ax.set_ylabel("Neighborhoods")
    ax.set_title(f"Distribution of neighborhood rates · {len(stable)} NTAs with ≥2,000 apartments")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out / "charts" / "07_nta_rate_distribution.png", bbox_inches="tight")
    plt.close(fig)

    return {
        "ntas": len(rows),
        "ntas_stable": len(stable),
        "unassigned_buildings": areas.get("(unassigned)", {}).get("buildings", 0),
        "top15_rate_count_overlap": overlap,
        "top_rate": top_rate[:8],
        "top_count": top_count[:8],
        "city_rate_stable": round(sum(r["open_c_5y"] for r in stable) * 100 / sum(r["apartments"] for r in stable), 2),
    }


def chart_age_and_history(db: sqlite3.Connection, buildings: list[dict], snapshot: str, out: Path) -> dict:
    """Age composition of open Class C and concentrated vs repeated findings."""
    # Open Class C by age band and borough
    rows = db.execute(
        f"""
        SELECT boroid,
          SUM(inspectiondate <= date(?,'-5 years')),
          SUM(inspectiondate > date(?,'-5 years') AND inspectiondate <= date(?,'-1 years')),
          SUM(inspectiondate > date(?,'-1 years') AND inspectiondate <= ?)
        FROM v WHERE violationstatus='Open' AND class='C'
          AND buildingid IN (
            SELECT buildingid FROM buildings b WHERE {ELIGIBLE}
          )
        GROUP BY boroid ORDER BY boroid
        """,
        (snapshot, snapshot, snapshot, snapshot, snapshot),
    ).fetchall()
    age_rows = []
    for boro, old, mid, recent in rows:
        total = old + mid + recent
        age_rows.append({
            "borough": BORO[boro], "older_than_5y": old, "1_to_5y": mid, "under_1y": recent,
            "total_open_c": total,
            "pct_older_than_5y": round(100 * old / total, 1) if total else None,
        })
    write_csv(out / "tables" / "open_c_age_by_borough.csv", age_rows, list(age_rows[0]))

    fig, ax = plt.subplots(figsize=(8, 4.5))
    y = range(len(age_rows))
    left = [0] * len(age_rows)
    series = [
        ("under_1y", "#2a9d8f", "Inspected in last year"),
        ("1_to_5y", "#e9c46a", "1–5 years ago"),
        ("older_than_5y", "#9c2f2f", "More than 5 years ago"),
    ]
    for key, color, label in series:
        vals = [r[key] for r in age_rows]
        ax.barh(list(y), vals, left=left, color=color, label=label)
        left = [a + b for a, b in zip(left, vals)]
    ax.set_yticks(list(y))
    ax.set_yticklabels([r["borough"] for r in age_rows])
    ax.invert_yaxis()
    ax.set_xlabel("Open Class C records in eligible buildings")
    ax.set_title("How old are currently open Class C records?")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "charts" / "08_open_c_age_by_borough.png", bbox_inches="tight")
    plt.close(fig)

    # Concentrated vs repeated: among buildings with ≥20 open C 5y, share of findings on busiest date
    # Use dates_bc_5y and open_c_5y as proxy; compute concentration for a sample via SQL for top buildings
    candidates = sorted((b for b in buildings if b["open_c_5y"] >= 20 and b["units"] >= 20),
                        key=lambda b: -b["open_c_5y"])[:500]
    ids = [b["id"] for b in candidates]
    if ids:
        placeholders = ",".join("?" * len(ids))
        lower5 = half_open_years(snapshot, 5)
        peaks = dict(db.execute(
            f"""
            SELECT buildingid, MAX(n) FROM (
              SELECT buildingid, inspectiondate, COUNT(*) n FROM v
              WHERE buildingid IN ({placeholders}) AND class='C' AND violationstatus='Open'
                AND inspectiondate > {lower5} AND inspectiondate <= ?
              GROUP BY buildingid, inspectiondate
            ) GROUP BY buildingid
            """,
            (*ids, snapshot),
        ).fetchall())
    else:
        peaks = {}

    conc_rows = []
    for b in candidates:
        peak = peaks.get(b["id"], 0)
        share = peak / b["open_c_5y"] if b["open_c_5y"] else 0
        conc_rows.append({
            "id": b["id"], "address": b["address"], "boro": BORO[b["boro"]], "units": b["units"],
            "open_c_5y": b["open_c_5y"], "dates_bc_5y": b["dates_bc_5y"],
            "peak_date_open_c": peak, "share_on_peak_date": round(share, 3),
        })
    write_csv(out / "tables" / "concentration_top_backlogs.csv", conc_rows, list(conc_rows[0]) if conc_rows else ["id"])

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter([r["dates_bc_5y"] for r in conc_rows], [r["share_on_peak_date"] for r in conc_rows],
               s=[max(8, r["open_c_5y"] / 5) for r in conc_rows], alpha=0.5, color="#1f4e5f", edgecolors="none")
    ax.set_xlabel("Distinct dates with B/C findings (last 5 years)")
    ax.set_ylabel("Share of open Class C (5y) on the single busiest date")
    ax.set_title("Concentrated on one date vs spread across visits\n(500 largest open-C backlogs, ≥20 apt)")
    fig.tight_layout()
    fig.savefig(out / "charts" / "09_concentrated_vs_repeated.png", bbox_inches="tight")
    plt.close(fig)

    high_spread = [r for r in conc_rows if r["dates_bc_5y"] >= 20 and r["share_on_peak_date"] <= 0.15]
    high_concentrated = [r for r in conc_rows if r["share_on_peak_date"] >= 0.5]
    return {
        "age_by_borough": age_rows,
        "buildings_compared_for_concentration": len(conc_rows),
        "spread_examples": high_spread[:5],
        "concentrated_examples": high_concentrated[:5],
        "pct_concentrated_half_or_more": round(100 * len(high_concentrated) / len(conc_rows), 1) if conc_rows else None,
        "pct_spread_20plus_dates": round(100 * len(high_spread) / len(conc_rows), 1) if conc_rows else None,
    }


def chart_context_example(buildings: list[dict], out: Path) -> dict:
    """Show how a selected building sits in the citywide rate distribution."""
    pool = [b for b in buildings if b["units"] >= 20]
    rates = sorted(b["rate_c_5y"] for b in pool)
    # Pick a building high on both if possible, else top by count
    both_candidates = sorted((b for b in pool if b["open_c_5y"] >= 50 and b["rate_c_5y"] >= 50),
                             key=lambda b: -b["open_c_5y"])
    example = both_candidates[0] if both_candidates else max(pool, key=lambda b: b["open_c_5y"])
    rate = example["rate_c_5y"]
    percentile = 100 * sum(1 for r in rates if r <= rate) / len(rates)

    same_boro = [b for b in pool if b["boro"] == example["boro"]]
    boro_rates = sorted(b["rate_c_5y"] for b in same_boro)
    boro_pct = 100 * sum(1 for r in boro_rates if r <= rate) / len(boro_rates)

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.hist(rates, bins=50, color="#c5d5d8", edgecolor="white")
    ax.axvline(rate, color="#b35c1e", linewidth=2, label=f"{example['address'][:40]}")
    ax.set_xlabel("Open Class C (last 5 years) per 100 apartments")
    ax.set_ylabel("Buildings (≥20 apartments)")
    ax.set_title("Selected building against the citywide rate distribution")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out / "charts" / "10_building_in_context.png", bbox_inches="tight")
    plt.close(fig)

    return {
        "example": {
            "id": example["id"], "address": example["address"], "borough": BORO[example["boro"]],
            "units": example["units"], "open_c_5y": example["open_c_5y"],
            "rate_c_5y": round(rate, 1), "nta": example["nta"],
            "city_percentile_among_20plus": round(percentile, 1),
            "borough_percentile_among_20plus": round(boro_pct, 1),
        }
    }


def write_findings(out: Path, facts: dict) -> None:
    boro = facts["borough"]["boroughs"]
    bronx = next(r for r in boro if r["borough"] == "Bronx")
    manhattan = next(r for r in boro if r["borough"] == "Manhattan")
    brooklyn = next(r for r in boro if r["borough"] == "Brooklyn")
    norm = facts["normalization"]
    nta = facts["nta"]
    age = facts["age_history"]
    ctx = facts["context"]["example"]
    filled = facts["nta_filled_from_tract"]

    lines = [
        "# Exploratory findings",
        "",
        f"Snapshot **{facts['snapshot']}**. Eligible stock: active buildings with 3+ apartments "
        f"({facts['eligible_buildings']:,} buildings, {facts['eligible_apartments']:,} apartments). "
        "Primary measure: currently open Class C records whose inspection date falls in the last 5 years. "
        "Open is administrative status in this snapshot, not proof of an unrepaired condition.",
        "",
        "Charts are in `charts/`. Supporting tables are in `tables/`. "
        "These findings are candidates for the final presentation; each must still be shown live in the dashboard.",
        "",
        "## Finding 1 — Normalization changes who stands out",
        "",
        f"Among buildings with ≥20 apartments, only **{norm['top40_overlap']} of the top 40** by open Class C count "
        f"(last 5 years) also appear in the top 40 by per-apartment rate. "
        f"**{norm['high_on_both']:,}** buildings sit in the top 5% on both measures "
        f"(n={norm['top5pct_n']} each). Those are the defensible shortlist seeds—not the raw count leaders alone.",
        "",
        f"Examples high on both include {', '.join(e['address'] + ' (' + e['boro'] + ')' for e in norm['examples_both'][:3])}.",
        "",
        "Charts: `03_rank_change_count_to_rate.png`, `04_count_vs_rate_scatter.png`.",
        "",
        "## Finding 2 — The Bronx holds disproportionate recent Class C backlog",
        "",
        f"The Bronx has **{bronx['share_of_city_apartments']}%** of eligible apartments but "
        f"**{bronx['share_of_city_open_c_5y']}%** of open Class C records inspected in the last 5 years "
        f"(concentration ratio {bronx['concentration_ratio']}). "
        f"Manhattan holds {manhattan['share_of_city_apartments']}% of apartments and "
        f"{manhattan['share_of_city_open_c_5y']}% of that backlog (ratio {manhattan['concentration_ratio']}). "
        f"Rates: Bronx **{bronx['open_c_5y_per_100']}** per 100 apartments vs Manhattan "
        f"**{manhattan['open_c_5y_per_100']}** and Brooklyn **{brooklyn['open_c_5y_per_100']}**.",
        "",
        "This is a geographic pattern in administrative records, not a ranking of borough safety.",
        "",
        "Charts: `01_borough_absolute_vs_rate.png`, `02_borough_concentration.png`.",
        "",
        "## Finding 3 — Neighborhood rates vary widely; absolute and normalized leaders differ",
        "",
        f"Among {nta['ntas_stable']} neighborhoods with ≥2,000 eligible apartments, "
        f"the citywide rate is **{nta['city_rate_stable']}** open Class C (5y) per 100 apartments. "
        f"Only **{nta['top15_rate_count_overlap']}** neighborhoods appear in both the top 15 by rate and the top 15 by count. "
        f"Highest rates are led by {', '.join(r['nta'] for r in nta['top_rate'][:3])}. "
        f"Largest absolute backlogs are led by {', '.join(r['nta'] for r in nta['top_count'][:3])}.",
        "",
        f"Neighborhood assignment used violation NTA names where present, and building-file 2020 tracts otherwise "
        f"({filled:,} buildings filled from tracts).",
        "",
        "Charts: `05_nta_top_rates.png`, `06_nta_top_counts.png`, `07_nta_rate_distribution.png`.",
        "",
        "## Finding 4 — Much of the open Class C total is older than five years—and that share differs by borough",
        "",
    ]
    for r in age["age_by_borough"]:
        lines.append(
            f"- **{r['borough']}**: {r['pct_older_than_5y']}% of open Class C in eligible buildings "
            f"was inspected more than 5 years before the snapshot "
            f"({r['older_than_5y']:,} of {r['total_open_c']:,})."
        )
    lines += [
        "",
        "That is why the default map uses the five-year window. Including the full open total without a toggle "
        "would mix recent findings with long administrative backlog.",
        "",
        "Chart: `08_open_c_age_by_borough.png`.",
        "",
        "## Finding 5 — Buildings with similar open totals can have very different histories",
        "",
        f"Among the 500 largest open Class C (5y) backlogs in buildings with ≥20 apartments, "
        f"**{age['pct_concentrated_half_or_more']}%** have at least half of those records on a single inspection date, "
        f"while **{age['pct_spread_20plus_dates']}%** spread B/C findings across 20+ dates with ≤15% on the peak date. "
        "Same headline count, different enforcement story—the original proposal’s point.",
        "",
        "Chart: `09_concentrated_vs_repeated.png`.",
        "",
        "## Worked context example (for the building-detail view)",
        "",
        f"**{ctx['address']}** ({ctx['borough']}, {ctx['units']} apartments, NTA {ctx['nta']}): "
        f"{ctx['open_c_5y']} open Class C (5y), **{ctx['rate_c_5y']}** per 100 apartments — "
        f"about the **{ctx['city_percentile_among_20plus']}th** percentile among ≥20-apartment buildings citywide "
        f"and the **{ctx['borough_percentile_among_20plus']}th** within its borough.",
        "",
        "Chart: `10_building_in_context.png`.",
        "",
        "## What these findings do not mean",
        "",
        "- Open records are not confirmed present hazards.",
        "- Rates are not the share of apartments affected.",
        "- Neighborhood differences include inspection activity, reporting, and housing stock composition.",
        "- The October 2026 heat-complaint policy change is visible as a hypothesis in the audit, not claimed as a causal finding here.",
        "",
    ]
    (out / "FINDINGS.md").write_text("\n".join(lines), encoding="utf-8")


def write_spec(out: Path, facts: dict) -> None:
    text = f"""# Analytical specification — final dashboard

Snapshot **{facts['snapshot']}**. Static GitHub Pages deployment. Local prep: Python stdlib + SQLite.

## Audience and decision

Someone deciding which rental buildings warrant a closer look at the administrative record—analyst, journalist, advocate, or course reviewer. The system shortlists using transparent measures; it does not score safety.

## Four coordinated views

### 1. Citywide neighborhood map (overview)

- **Mark:** choropleth of 2020 NTAs (NYC only; no pan to other states).
- **Default measure:** open Class C inspected in `(snapshot−5y, snapshot]`, per 100 eligible apartments.
- **Toggles:** absolute count; all open Class C (any inspection age); open B+C (5y) rate.
- **Denominator:** active buildings, 3+ apartments, assigned to the NTA (violation name or building tract). Unassigned and low-coverage areas use a distinct missing encoding, not zero.
- **Interaction:** click/brush neighborhood → filters the building plot and updates KPI strip. Filter ≠ destroy context: city reference rate stays visible.

### 2. Building comparison plot (zoom / filter)

- **Population:** eligible buildings in the current geographic selection (or citywide).
- **Default encoding:** x = open Class C (5y) count (log), y = rate per 100 apartments (log), optional size = apartments.
- **Alternative encoding (proposal-faithful):** x = distinct dates with B/C findings since 2012-10-01, y = open B/C (5y).
- **Interaction:** brush a region → linked highlight; click one building → selects it without clearing the brushed reference set. Search by address/ID.
- **Guardrail:** “Highest rate” table defaults to units ≥ 20; user can lower.

### 3. Building in context + inspection timeline (details)

- **Context:** histogram or density of the comparison population’s rate (or count), with the selected building marked; percentile text for city and current geography.
- **Timeline:** bars by inspection date since 2012-10-01 (or full range with pre-base visually distinguished); height = records that day; color/stack by class; click bar → filter notices to that date.
- **Summary metrics:** apartments, open C / B/C (5y and all), dates with B/C findings, reissued count, oldest open C inspection date. No composite risk score.

### 4. Evidence panel (details on demand)

- **One panel**, not two overlapping notice lists.
- Tabs or chips: matching selection / full building history.
- Lazy-load gzipped notice shard for that building (GitHub Pages). Show class, inspection date, status, order, apartment, description.
- Explicit caveat on every view: open = recorded open in the 2026-11-30 snapshot.

## Cross-view rules

- Selection styling is identical everywhere (one accent).
- Chips show active geography, measure, brush, and building; each is dismissible; Reset clears all.
- Filtering changes the population; highlighting does not. Selecting a building never removes the reference distribution needed to read it.
- Empty, missing, and zero are visually distinct.

## Data products the exporter must build

1. `meta.json` — snapshot, definitions, city reference rates.
2. `nta.json` + geometry — measures and denominators per NTA.
3. `buildings.json` (columnar / compressed) — one row per eligible building with precomputed measures.
4. `notices/{{shard}}.json.gz` — ~4k shards keyed by building ID.
5. Optional `cd.json` backup geography.

## Out of scope for Dec 17

- Condition-level recurrence as a primary view.
- Keyword condition classifiers.
- Live Open Data as the notice source (snapshot consistency).
- Public backend / DuckDB in the browser.
"""
    (out / "SPEC.md").write_text(text, encoding="utf-8")


def write_wireframe(out: Path) -> None:
    text = """# Wireframe — layout and interaction

One column on mobile; two zones on desktop. High contrast; body text ≥ 16px; chart labels ≥ 12px.

```
┌──────────────────────────────────────────────────────────────────────────┐
│ TITLE: Which NYC Rental Buildings Need Another Inspection?               │
│ Snapshot 2026-11-30 · Eligible: active, 3+ apartments · [Definitions ▾] │
│ Measure: [Open C · 5y rate ▾]   Geography: [All NYC ▾]   [Reset]         │
│ Chips: (none)                                                            │
├────────────────────────────────────────────┬─────────────────────────────┤
│                                            │  KPI                         │
│  VIEW 1 — Neighborhood map                 │  Buildings in view           │
│  (NYC only choropleth)                     │  Open C (5y)                 │
│                                            │  Rate / city rate            │
│                                            │                              │
│                                            │  VIEW 2 — Building plot      │
│                                            │  log count × log rate        │
│                                            │  brush + click               │
│                                            │  table: top by rate (≥20)    │
├────────────────────────────────────────────┴─────────────────────────────┤
│  VIEW 3 — Selected building                                              │
│  Address · ID · apartments · percentile vs city / vs selection           │
│  [distribution spark/histogram with marker]                              │
│  Inspection timeline (brushable)                                         │
├──────────────────────────────────────────────────────────────────────────┤
│  VIEW 4 — Evidence                                                       │
│  [Matching filters] [Full history]     notices lazy-loaded from shard    │
└──────────────────────────────────────────────────────────────────────────┘
```

## First-load story (for the recording)

1. City map on 5y open-C rate → Bronx / specific NTAs elevated vs housing stock.
2. Toggle to absolute counts → different neighborhood leaders.
3. Brush a high-rate neighborhood → building plot updates.
4. Select a building high on both count and rate → percentile context + timeline shows spread vs spike.
5. Open a timeline date → read original notices.
6. State limitations once, briefly.

## Interaction checklist (reviewer feedback)

- [ ] Comparative geography (not Staten Island only)
- [ ] Absolute vs normalized
- [ ] Building distribution / unusualness
- [ ] Linked selection + brush
- [ ] Details on demand (not pages of notices up front)
- [ ] Readable contrast and type
"""
    (out / "WIREFRAME.md").write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=config.STAGED_DB)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "charts").mkdir(exist_ok=True)
    (args.output / "tables").mkdir(exist_ok=True)
    style()

    db = connect(args.database)
    snapshot = db.execute("SELECT value FROM meta WHERE key='snapshot_date'").fetchone()[0]
    started = time.monotonic()
    print("Loading eligible buildings...", flush=True)
    buildings = load_buildings(db, snapshot)
    filled = assign_nta(buildings, config.REFERENCE_DIR)
    print(f"  {len(buildings):,} buildings; {filled:,} NTA filled from tract ({time.monotonic()-started:.1f}s)", flush=True)

    facts = {
        "snapshot": snapshot,
        "eligible_buildings": len(buildings),
        "eligible_apartments": sum(b["units"] for b in buildings),
        "nta_filled_from_tract": filled,
    }
    print("Borough comparison...", flush=True)
    facts["borough"] = chart_borough(buildings, args.output)
    print("Normalization...", flush=True)
    facts["normalization"] = chart_normalization(buildings, args.output)
    print("Neighborhoods...", flush=True)
    facts["nta"] = chart_nta(buildings, args.output)
    print("Age and history...", flush=True)
    facts["age_history"] = chart_age_and_history(db, buildings, snapshot, args.output)
    print("Context example...", flush=True)
    facts["context"] = chart_context_example(buildings, args.output)

    write_findings(args.output, facts)
    write_spec(args.output, facts)
    write_wireframe(args.output)
    (args.output / "facts.json").write_text(json.dumps(facts, indent=1, default=str), encoding="utf-8")
    print(f"Wrote {args.output}/FINDINGS.md and charts ({time.monotonic()-started:.1f}s)")


if __name__ == "__main__":
    main()
