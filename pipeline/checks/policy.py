"""Policy regime: does the October 1, 2026 change to heat-complaint handling show in violations?

Until then, later heat or hot-water complaints from a building were treated as
duplicates of the first and closed with it. From October 1, 2026 HPD attempts
an inspection for every non-anonymous complaining apartment. That concerns
complaints, not violations, but it could change how many apartments per
building receive a heat or hot-water violation.
"""
from __future__ import annotations

from ..report import Context, Section, Table, pct

HEAT_SECTIONS = ("27-2029", "27-2031")   # heat; hot water
MIN_RECORDS, MIN_SHARE = 500, 0.8


def run(ctx: Context) -> Section:
    s = Section("policy", "Policy regime",
                "Heat and hot-water violations in October and November of each year, 2019 to 2026.")

    like = " OR ".join("t.novdescription LIKE ?" for _ in HEAT_SECTIONS)
    _, matched = ctx.query(
        f"SELECT v.ordernumber, COUNT(*), MAX(v.id) FROM v JOIN vtext t ON t.id = v.id WHERE {like} GROUP BY 1",
        tuple(f"%{section}%" for section in HEAT_SECTIONS))
    totals = dict(ctx.query("SELECT ordernumber, COUNT(*) FROM v GROUP BY 1")[1])
    body, heat_orders = [], []
    for order, n, example_id in sorted(matched, key=lambda r: -r[1])[:15]:
        share = n / totals[order]
        chosen = n >= MIN_RECORDS and share >= MIN_SHARE
        if chosen:
            heat_orders.append(order)
        example = ctx.scalar("SELECT substr(novdescription, 1, 120) FROM vtext WHERE id = ?", (example_id,))
        body.append([order, n, totals[order], round(100 * share, 1), "yes" if chosen else "", example])
    s.add(Table("heat_orders", "Order numbers whose descriptions cite the heat or hot-water sections",
                ["order", "records_citing_section", "records_with_order", "pct", "used", "example_description"], body,
                note=f"Used = at least {MIN_RECORDS} records and at least {int(MIN_SHARE * 100)}% of the order's records cite "
                     f"{' or '.join(HEAT_SECTIONS)}."))
    s.facts["heat_order_numbers"] = heat_orders
    if not heat_orders:
        s.notes.append("No order number qualified; the seasonal comparison was skipped.")
        return s

    marks = ",".join("?" * len(heat_orders))
    _, rows = ctx.query(
        "SELECT substr(d, 1, 7), COUNT(*), COUNT(DISTINCT buildingid), SUM(records), SUM(apartments >= 2), "
        "AVG(apartments), MAX(apartments), SUM(apartments = 0) FROM "
        "(SELECT buildingid, inspectiondate d, COUNT(*) records, COUNT(DISTINCT apartment) apartments FROM v "
        f"WHERE ordernumber IN ({marks}) AND inspectiondate >= '2019-10-01' "
        "AND substr(inspectiondate, 6, 2) IN ('10', '11') GROUP BY 1, 2) GROUP BY 1 ORDER BY 1", tuple(heat_orders))
    body = [[month, visits, buildings, records, round(records / visits, 2), multi, pct(multi, visits, 1),
             round(mean, 2), most, none]
            for month, visits, buildings, records, multi, mean, most, none in rows]
    s.add(Table("heat_season_start", "Heat and hot-water violations, October and November",
                ["month", "building_dates", "buildings", "records", "records_per_building_date",
                 "building_dates_with_2plus_apartments", "pct", "mean_apartments_per_building_date",
                 "max_apartments", "building_dates_without_apartment"], body,
                note="A building-date is one building on one inspection date. November 2026 is cut short by the snapshot "
                     "and by approval lag, so compare October with October."))
    october = {r[0][:4]: r[6] for r in body if r[0].endswith("-10")}
    s.facts["october_pct_building_dates_with_2plus_apartments"] = october
    s.facts["october_records"] = {r[0][:4]: r[3] for r in body if r[0].endswith("-10")}
    return s
