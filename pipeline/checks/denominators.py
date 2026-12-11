"""Denominators: which buildings can carry a per-apartment rate, and how stable is it?

Rates are always ratio-of-sums: 100 x matching open records / apartments, over
every eligible building including those with no matching record.
"""
from __future__ import annotations

from ..config import BOROUGHS
from ..report import Context, Section, Table, pct, quantile

ACTIVE = "b.recordstatus = 'Active' AND b.lifecycle = 'Building'"
SIZE_BANDS = [(3, 5), (6, 9), (10, 19), (20, 49), (50, 99), (100, 10**9)]
MIN_UNIT_THRESHOLDS = [3, 6, 10, 20]


def band_label(low: int, high: int) -> str:
    return f"{low}+" if high >= 10**9 else f"{low}-{high}"


def run(ctx: Context) -> Section:
    s = Section("denominators", "Rate denominators",
                "Compares candidate eligible populations and tests how sensitive per-apartment rates are to small buildings.")

    _, raw = ctx.query(
        "SELECT b.buildingid, b.boroid, b.legalclassa, b.managementprogram = 'NYCHA', "
        "COALESCE(a.n, 0), COALESCE(a.open_bc, 0), COALESCE(a.open_c, 0), COALESCE(a.open_c_5y, 0), "
        "COALESCE(a.open_bc_5y, 0), b.housenumber || ' ' || b.streetname "
        f"FROM buildings b LEFT JOIN bagg a USING (buildingid) WHERE {ACTIVE} AND b.legalclassa >= 1")
    keys = ("id", "boro", "units", "nycha", "records", "open_bc", "open_c", "open_c_5y", "open_bc_5y", "address")
    stock = [dict(zip(keys, row)) for row in raw]
    _, ((all_open_bc, all_open_c, all_open_c_5y),) = ctx.query(
        "SELECT SUM(open_bc), SUM(open_c), SUM(open_c_5y) FROM bagg")

    candidates = {
        "active, 1+ apartments": lambda b: True,
        "active, 3+ apartments": lambda b: b["units"] >= 3,
        "active, 3+ apartments, excluding NYCHA": lambda b: b["units"] >= 3 and not b["nycha"],
        "active, 6+ apartments": lambda b: b["units"] >= 6,
        "active, 1-2 apartments (for contrast)": lambda b: b["units"] <= 2,
    }
    body = []
    for name, keep in candidates.items():
        group = [b for b in stock if keep(b)]
        units = sum(b["units"] for b in group)
        open_c = sum(b["open_c"] for b in group)
        open_c_5y = sum(b["open_c_5y"] for b in group)
        body.append([
            name, len(group), units,
            pct(sum(1 for b in group if b["records"] == 0), len(group), 1),
            pct(sum(1 for b in group if b["open_c"] == 0), len(group), 1),
            pct(sum(b["open_bc"] for b in group), all_open_bc, 1), pct(open_c, all_open_c, 1),
            round(100 * open_c / units, 2), round(100 * open_c_5y / units, 2),
        ])
    s.add(Table("candidate_populations", "Candidate eligible populations",
                ["population", "buildings", "apartments", "pct_buildings_with_no_record_at_all",
                 "pct_buildings_with_no_open_c", "pct_of_all_open_bc_captured", "pct_of_all_open_c_captured",
                 "open_c_per_100_apartments", "open_c_last_5y_per_100_apartments"], body,
                note="'Last 5 years' counts open Class C records inspected within five years of the snapshot."))
    s.facts["candidate_populations"] = {r[0]: {"buildings": r[1], "apartments": r[2]} for r in body}

    eligible = [b for b in stock if b["units"] >= 3]
    city_units = sum(b["units"] for b in eligible)

    body = []
    for boro in sorted(BOROUGHS):
        group = [b for b in eligible if b["boro"] == boro]
        units = sum(b["units"] for b in group)
        rates = [100 * b["open_c_5y"] / b["units"] for b in group]
        body.append([
            BOROUGHS[boro], len(group), units,
            sum(b["open_c"] for b in group), round(100 * sum(b["open_c"] for b in group) / units, 2),
            sum(b["open_c_5y"] for b in group), round(100 * sum(b["open_c_5y"] for b in group) / units, 2),
            round(sum(rates) / len(rates), 2),
            sum(b["open_bc_5y"] for b in group), round(100 * sum(b["open_bc_5y"] for b in group) / units, 2),
        ])
    body.append([
        "All", len(eligible), city_units,
        sum(b["open_c"] for b in eligible), round(100 * sum(b["open_c"] for b in eligible) / city_units, 2),
        sum(b["open_c_5y"] for b in eligible), round(100 * sum(b["open_c_5y"] for b in eligible) / city_units, 2),
        round(sum(100 * b["open_c_5y"] / b["units"] for b in eligible) / len(eligible), 2),
        sum(b["open_bc_5y"] for b in eligible), round(100 * sum(b["open_bc_5y"] for b in eligible) / city_units, 2),
    ])
    s.add(Table("borough_rates", "Borough rates over active buildings with 3+ apartments",
                ["borough", "buildings", "apartments", "open_c", "open_c_per_100", "open_c_last_5y",
                 "open_c_last_5y_per_100", "mean_of_building_rates_last_5y", "open_bc_last_5y",
                 "open_bc_last_5y_per_100"], body,
                note="Compare the ratio-of-sums rate with the mean of building rates: the mean is pulled up by small buildings, "
                     "which is why building rates are not averaged."))
    s.facts["borough_open_c_last_5y_per_100"] = {r[0]: r[6] for r in body}

    body = []
    for low, high in SIZE_BANDS:
        group = [b for b in eligible if low <= b["units"] <= high]
        rates = sorted(100 * b["open_c_5y"] / b["units"] for b in group)
        units = sum(b["units"] for b in group)
        body.append([
            band_label(low, high), len(group), units,
            pct(sum(1 for r in rates if r == 0), len(rates), 1),
            round(100 * sum(b["open_c_5y"] for b in group) / units, 2),
            round(quantile(rates, 0.5), 1), round(quantile(rates, 0.9), 1), round(quantile(rates, 0.99), 1),
            round(rates[-1], 1), sum(1 for r in rates if r >= 100),
        ])
    s.add(Table("rate_by_size", "Open Class C (inspected in the last 5 years) per 100 apartments, by building size",
                ["apartments", "buildings", "apartment_units", "pct_buildings_at_zero", "band_rate_per_100",
                 "building_rate_p50", "p90", "p99", "max", "buildings_at_100_or_more"], body,
                note="If the upper percentiles fall steeply with size, the highest building rates are produced by small denominators."))

    body = []
    by_count = sorted(eligible, key=lambda b: (-b["open_c_5y"], b["id"]))[:50]
    count_ids = {b["id"] for b in by_count}
    for minimum in MIN_UNIT_THRESHOLDS:
        pool = [b for b in eligible if b["units"] >= minimum]
        by_rate = sorted(pool, key=lambda b: (-b["open_c_5y"] / b["units"], b["id"]))[:50]
        sizes = sorted(b["units"] for b in by_rate)
        body.append([minimum, len(pool), len(count_ids & {b["id"] for b in by_rate}),
                     quantile(sizes, 0.5), sizes[0], sizes[-1],
                     quantile(sorted(b["open_c_5y"] for b in by_rate), 0.5)])
    count_sizes = sorted(b["units"] for b in by_count)
    s.add(Table("top50_overlap", "Top 50 buildings by count against top 50 by rate, at different minimum sizes",
                ["minimum_apartments", "buildings_in_pool", "in_both_top_50", "median_apartments_in_rate_top_50",
                 "smallest", "largest", "median_open_c_in_rate_top_50"], body,
                note=f"The top 50 by count have a median of {quantile(count_sizes, 0.5)} apartments "
                     f"(range {count_sizes[0]}-{count_sizes[-1]}). Measure: open Class C inspected in the last 5 years."))
    s.facts["top50_overlap_by_minimum_apartments"] = {r[0]: r[2] for r in body}

    def listing(buildings):
        return [[b["id"], BOROUGHS[b["boro"]], b["address"], b["units"], b["open_c_5y"],
                 round(100 * b["open_c_5y"] / b["units"], 1), b["open_c"], "yes" if b["nycha"] else ""]
                for b in buildings]

    columns = ["buildingid", "borough", "address", "apartments", "open_c_last_5y", "per_100_apartments",
               "open_c_all_ages", "nycha"]
    s.add(Table("top_by_count", "Fifteen buildings with the most open Class C records (last 5 years)", columns,
                listing(by_count[:15]), note="A list for checking the data, not a ranking of buildings."))
    by_rate_20 = sorted((b for b in eligible if b["units"] >= 20),
                        key=lambda b: (-b["open_c_5y"] / b["units"], b["id"]))[:15]
    s.add(Table("top_by_rate_20plus", "Fifteen highest rates among buildings with 20+ apartments", columns,
                listing(by_rate_20), note="A list for checking the data, not a ranking of buildings."))
    return s
