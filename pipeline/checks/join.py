"""Join: how violation records attach to the building file, and where they land."""
from __future__ import annotations

from ..config import BOROUGHS
from ..report import Context, Section, Table, pct

# Mutually exclusive groups, evaluated in order.
GROUP = (
    "CASE WHEN b.buildingid IS NULL THEN '1: not in building file' "
    "WHEN b.recordstatus <> 'Active' THEN '2: inactive or pending record' "
    "WHEN b.lifecycle <> 'Building' THEN '3: active, not a standing building' "
    "WHEN COALESCE(b.legalclassa, 0) = 0 THEN '4: active, no apartments recorded' "
    "WHEN b.legalclassa <= 2 THEN '5: active, 1-2 apartments' "
    "WHEN b.managementprogram = 'NYCHA' THEN '6: active, 3+ apartments, NYCHA' "
    "ELSE '7: active, 3+ apartments, other' END"
)


def run(ctx: Context) -> Section:
    s = Section("join", "Join to the building file",
                "Match rates on building ID, and what kinds of buildings the violation records belong to.")

    _, rows = ctx.query(
        "SELECT a.boroid, COUNT(*), SUM(b.buildingid IS NULL), SUM(a.n), "
        "SUM(CASE WHEN b.buildingid IS NULL THEN a.n ELSE 0 END), "
        "SUM(CASE WHEN b.buildingid IS NULL THEN a.open_bc ELSE 0 END), "
        "SUM(b.boroid IS NOT NULL AND b.boroid <> a.boroid) "
        "FROM bagg a LEFT JOIN buildings b USING (buildingid) GROUP BY 1 ORDER BY 1")
    body = [[BOROUGHS[b], n, miss, pct(miss, n, 3), records, miss_records, pct(miss_records, records, 3),
             miss_open, wrong] for b, n, miss, records, miss_records, miss_open, wrong in rows]
    s.add(Table("match_by_borough", "Buildings with violation records that are missing from the building file",
                ["borough", "buildings_with_records", "unmatched_buildings", "unmatched_pct", "records",
                 "records_in_unmatched", "records_pct", "open_bc_in_unmatched", "borough_disagrees"], body,
                note="The building file used here was downloaded on the snapshot date."))
    s.facts.update(unmatched_buildings=sum(r[2] for r in body), records_in_unmatched_buildings=sum(r[5] for r in body),
                   records_in_unmatched_pct=pct(sum(r[5] for r in body), sum(r[4] for r in body), 3))

    _, rows = ctx.query(
        f"SELECT {GROUP} grp, COUNT(*), SUM(a.n), SUM(a.n_open), SUM(a.open_bc), SUM(a.open_c), SUM(a.open_c_5y) "
        "FROM bagg a LEFT JOIN buildings b USING (buildingid) GROUP BY 1 ORDER BY 1")
    totals = [sum(r[i] for r in rows) for i in range(1, 7)]
    s.add(Table("records_by_building_group", "Where violation records land",
                ["building_group", "buildings_with_records", "records", "records_pct", "open", "open_bc",
                 "open_bc_pct", "open_c", "open_c_pct", "open_c_inspected_last_5_years", "pct"],
                [[g, n, r, pct(r, totals[1]), o, bc, pct(bc, totals[3]), c, pct(c, totals[4]), c5, pct(c5, totals[5])]
                 for g, n, r, o, bc, c, c5 in rows],
                note="Groups 6 and 7 together are the provisional population for per-apartment rates."))
    for g, n, r, o, bc, c, c5 in rows:
        s.facts[f"open_bc_pct[{g}]"] = pct(bc, totals[3])

    s.add(ctx.table(
        "largest_unmatched", "Unmatched buildings with the most records",
        "SELECT a.buildingid, a.boroid, a.n records, a.n_open open, a.open_bc FROM bagg a "
        "LEFT JOIN buildings b USING (buildingid) WHERE b.buildingid IS NULL ORDER BY a.n DESC LIMIT 10"))
    return s
