"""Coverage: which periods does the file actually represent, and how complete are the edges?"""
from __future__ import annotations

from ..config import BOROUGHS
from ..report import Context, Section, Table, pct

CLASS_COUNTS = "SUM(class='A') a, SUM(class='B') b, SUM(class='C') c, SUM(class='I') i"


def run(ctx: Context) -> Section:
    s = Section("coverage", "Coverage",
                "Tests HPD's statement that the file starts from violations open on the base date, "
                "and measures how complete the most recent weeks are.")

    s.add(ctx.table(
        "by_inspection_year", "Records by inspection year",
        f"SELECT substr(inspectiondate, 1, 4) year, COUNT(*) records, {CLASS_COUNTS}, "
        "SUM(violationstatus='Open') open, ROUND(100.0 * SUM(violationstatus='Open') / COUNT(*), 1) open_pct "
        "FROM v GROUP BY 1 ORDER BY 1",
        note="open_pct is the share of that year's records currently recorded open. "
             "Years before the base date hold only records that were still open on it.",
        max_rows=70,
    ))

    _, rows = ctx.query(
        "SELECT boroid, COUNT(*) records, "
        "MIN(CASE WHEN violationstatus='Close' AND currentstatusdate >= '1960-01-01' THEN currentstatusdate END), "
        "SUM(violationstatus='Close' AND currentstatusdate < :base), "
        "SUM(inspectiondate < :base), "
        "SUM(inspectiondate < :base AND violationstatus='Open'), "
        "SUM(violationstatus='Open') "
        "FROM v GROUP BY boroid ORDER BY boroid", ctx.dates)
    body, totals = [], [0, 0, 0, 0, 0]
    for boro, records, earliest, closed_before, pre, pre_open, open_all in rows:
        body.append([BOROUGHS[boro], records, earliest, closed_before, pre, pct(pre, records),
                     pre_open, open_all, pct(pre_open, open_all)])
        for i, value in enumerate((records, closed_before, pre, pre_open, open_all)):
            totals[i] += value
    body.append(["All", totals[0], min(r[2] for r in body), totals[1], totals[2], pct(totals[2], totals[0]),
                 totals[3], totals[4], pct(totals[3], totals[4])])
    s.add(Table("base_date_floor", "Evidence for the base-date floor, by borough",
                ["borough", "records", "earliest_status_date_on_a_closed_record",
                 "closed_records_with_status_date_before_base", "records_inspected_before_base",
                 "pct_of_records", "open_records_inspected_before_base", "open_records",
                 "pct_of_open_records"], body,
                note="If the file were a full history, closed records would carry status dates before the base date."))
    s.facts.update(
        earliest_closed_status_date=body[-1][2],
        closed_with_status_before_base=totals[1],
        pct_records_inspected_before_base=pct(totals[2], totals[0]),
        pct_open_records_inspected_before_base=pct(totals[3], totals[4]),
    )

    s.add(ctx.table(
        "monthly_since_base", "Records by inspection month since the base date",
        f"SELECT substr(inspectiondate, 1, 7) month, COUNT(*) records, {CLASS_COUNTS}, "
        "SUM(violationstatus='Open') open, COUNT(DISTINCT buildingid) buildings "
        "FROM v WHERE inspectiondate >= :base GROUP BY 1 ORDER BY 1",
        {"base": ctx.base}, max_rows=0,
        note="Full monthly series is in the CSV (too long to print).",
    ))

    s.add(ctx.table(
        "last_60_days", "Records by inspection date, final 60 days before the snapshot",
        f"SELECT inspectiondate, COUNT(*) records, {CLASS_COUNTS} FROM v "
        "WHERE inspectiondate > date(:snap, '-60 days') GROUP BY 1 ORDER BY 1",
        {"snap": ctx.snapshot}, max_rows=0,
        note="Daily series is in the CSV. Use it to see where recent counts thin out.",
    ))

    # How long after an inspection does a record normally appear (approval lag)?
    # Measured on a settled month so the answer is not truncated by the snapshot.
    _, rows = ctx.query(
        "SELECT CASE WHEN d < 0 THEN '0: before inspection' WHEN d = 0 THEN '1: same day' "
        "WHEN d <= 3 THEN '2: 1-3 days' WHEN d <= 7 THEN '3: 4-7 days' WHEN d <= 14 THEN '4: 8-14 days' "
        "WHEN d <= 30 THEN '5: 15-30 days' ELSE '6: over 30 days' END lag, COUNT(*) "
        "FROM (SELECT CAST(julianday(approveddate) - julianday(inspectiondate) AS INTEGER) d FROM v "
        "WHERE inspectiondate >= date(:snap, '-150 days') AND inspectiondate < date(:snap, '-60 days')) "
        "GROUP BY 1 ORDER BY 1", {"snap": ctx.snapshot})
    total = sum(r[1] for r in rows)
    running, body = 0, []
    for lag, count in rows:
        running += count
        body.append([lag, count, pct(count, total), pct(running, total)])
    s.add(Table("approval_lag", "Days from inspection to approval, inspections 150 to 60 days before the snapshot",
                ["lag", "records", "pct", "cumulative_pct"], body,
                note="A record is not published before approval, so this lag bounds how incomplete the last weeks are."))

    _, rows = ctx.query(
        "SELECT substr(inspectiondate, 1, 7) month, COUNT(*) FROM v "
        "WHERE inspectiondate >= date(:snap, 'start of month', '-13 months') GROUP BY 1 ORDER BY 1",
        {"snap": ctx.snapshot})
    s.facts["records_by_month_last_14_months"] = dict(rows)
    return s
