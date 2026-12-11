"""Recurrence feasibility: can repeated findings be identified defensibly?

This section reports distributions only. A repeated order number is not proof
that one condition persisted or returned; broad orders (for example "repair the
broken or defective ...") cover many different conditions.
"""
from __future__ import annotations

import re

from ..report import Context, Section, Table, pivot, pct

STANDARD_UNIT = re.compile(r"^(\d{1,4}[A-Z]{0,2}|[A-Z]{1,2}\d{1,4}|\d{1,3}-?[A-Z]\d?|[A-Z])$")
DATE_BUCKET = ("CASE WHEN dates = 1 THEN '1 date' WHEN dates = 2 THEN '2 dates' WHEN dates = 3 THEN '3 dates' "
               "WHEN dates <= 5 THEN '4-5 dates' ELSE '6+ dates' END")
GAP_BUCKET = ("CASE WHEN gap <= 30 THEN '1: within 30 days' WHEN gap <= 180 THEN '2: 31-180 days' "
              "WHEN gap <= 365 THEN '3: 181-365 days' ELSE '4: over 1 year' END")


def run(ctx: Context) -> Section:
    s = Section("recurrence", "Recurrence feasibility",
                "Tests whether the apartment and order-number fields can support a repeated-findings measure "
                "for Class B and C records inspected since the base date.")

    _, rows = ctx.query("SELECT class, COUNT(*), COUNT(apartment), COUNT(story) FROM v GROUP BY 1 ORDER BY 1")
    s.add(Table("apartment_coverage", "Apartment and story fields by class",
                ["class", "records", "with_apartment", "apartment_pct", "with_story", "story_pct"],
                [[c, n, a, pct(a, n, 1), st, pct(st, n, 1)] for c, n, a, st in rows],
                note="A record without an apartment usually concerns a public area or the whole building."))

    _, rows = ctx.query("SELECT apartment, COUNT(*) FROM v WHERE apartment IS NOT NULL GROUP BY 1")
    standard = sum(n for value, n in rows if STANDARD_UNIT.match(value.strip().upper()))
    total = sum(n for _, n in rows)
    odd = sorted(((n, value) for value, n in rows if not STANDARD_UNIT.match(value.strip().upper())), reverse=True)
    s.facts.update(distinct_apartment_values=len(rows), apartment_values_standard_pct=pct(standard, total))
    s.add(Table("unusual_apartment_values", "Most common apartment values that do not look like a unit number",
                ["apartment", "records"], [[value, n] for n, value in odd[:20]],
                note=f"{pct(standard, total)}% of records with an apartment use a conventional unit label "
                     f"({len(rows):,} distinct values in all)."))

    # One row per building, apartment, order number and inspection date.
    ctx.db.execute(
        "CREATE TEMP TABLE rec AS SELECT buildingid, COALESCE(apartment, '') apt, ordernumber, inspectiondate d, "
        "COUNT(*) n, SUM(violationstatus='Open') nopen, "
        "MAX(CASE WHEN violationstatus='Close' THEN currentstatusdate END) last_closed "
        "FROM v WHERE class IN ('B', 'C') AND inspectiondate >= :base GROUP BY 1, 2, 3, 4", {"base": ctx.base})
    ctx.db.execute(
        "CREATE TEMP TABLE recg AS SELECT buildingid, apt, ordernumber, COUNT(*) dates, SUM(n) records "
        "FROM rec GROUP BY 1, 2, 3")

    _, rows = ctx.query(
        f"SELECT CASE WHEN apt = '' THEN 'no apartment recorded' ELSE 'apartment recorded' END, {DATE_BUCKET}, "
        "COUNT(*), SUM(records) FROM recg GROUP BY 1, 2 ORDER BY 1, 2")
    scope_totals = {}
    for scope, _, groups, records in rows:
        g, r = scope_totals.get(scope, (0, 0))
        scope_totals[scope] = (g + groups, r + records)
    s.add(Table("repeat_distribution", "Same building, apartment and order number: on how many distinct dates?",
                ["scope", "distinct_dates", "groups", "groups_pct", "records", "records_pct"],
                [[scope, bucket, g, pct(g, scope_totals[scope][0]), r, pct(r, scope_totals[scope][1])]
                 for scope, bucket, g, r in rows],
                note="Class B and C, inspected since the base date. A group is one building + apartment + order number."))
    apt_rows = [r for r in rows if r[0] == "apartment recorded"]
    s.facts["apartment_groups"] = scope_totals.get("apartment recorded", (0, 0))[0]
    s.facts["apartment_groups_on_2plus_dates_pct"] = pct(
        sum(r[2] for r in apt_rows if r[1] != "1 date"), scope_totals.get("apartment recorded", (0, 1))[0])

    # Consecutive findings within a group: what was the earlier record's status when the later one was written?
    _, rows = ctx.query(
        "SELECT CASE WHEN apt = '' THEN 'no apartment recorded' ELSE 'apartment recorded' END scope, "
        "CASE WHEN pn > 0 THEN 'earlier finding still recorded open at snapshot' "
        "WHEN pc < d THEN 'earlier finding closed before the later inspection' "
        f"ELSE 'earlier finding closed on or after the later inspection' END relation, {GAP_BUCKET} gap_bucket, COUNT(*) "
        "FROM (SELECT apt, d, LAG(nopen) OVER w pn, LAG(last_closed) OVER w pc, "
        "julianday(d) - julianday(LAG(d) OVER w) gap FROM rec "
        "WINDOW w AS (PARTITION BY buildingid, apt, ordernumber ORDER BY d)) WHERE gap IS NOT NULL GROUP BY 1, 2, 3")
    columns, body = pivot([(f"{scope} / {relation}", gap, n) for scope, relation, gap, n in rows],
                          "scope / status of earlier finding")
    for r in body:
        r.append(sum(r[1:]))
    s.add(Table("consecutive_pairs", "Consecutive findings in the same group, by gap and status of the earlier one",
                columns + ["all"], body,
                note="'Closed before the later inspection' is the only pattern consistent with a newly documented "
                     "finding after an administrative closure. It still does not prove the condition returned."))
    pairs = sum(r[-1] for r in body)
    closed_before = sum(r[-1] for r in body if "closed before" in r[0])
    s.facts.update(consecutive_pairs=pairs, pairs_closed_before_later_finding=closed_before,
                   pairs_closed_before_later_finding_pct=pct(closed_before, pairs, 1))

    _, rows = ctx.query(
        "SELECT ordernumber, COUNT(*), SUM(records) FROM recg WHERE apt <> '' AND dates >= 3 "
        "GROUP BY 1 ORDER BY 2 DESC LIMIT 15")
    latest = dict(ctx.query("SELECT ordernumber, MAX(id) FROM v GROUP BY 1")[1])
    body = []
    for order, groups, records in rows:
        example = ctx.scalar("SELECT substr(novdescription, 1, 110) FROM vtext WHERE id = ?", (latest[order],))
        body.append([order, groups, records, example])
    s.add(Table("orders_in_repeats", "Order numbers most often found on three or more dates in one apartment",
                ["order", "groups", "records", "example_description"], body,
                note="If broad repair orders dominate, order number alone cannot define 'the same condition'."))
    return s
