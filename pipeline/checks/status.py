"""Status semantics: what "open" and "closed" contain, and how old open records are."""
from __future__ import annotations

from ..config import BOROUGHS
from ..report import Context, Section, Table, pivot, pct

# Age is measured from the inspection date to the snapshot date.
AGE_BAND = (
    "CASE WHEN inspectiondate < :base THEN '6: inspected before base date' "
    "WHEN age < 0 THEN '0: dated after snapshot' WHEN age < 90 THEN '1: under 90 days' "
    "WHEN age < 365 THEN '2: 90-364 days' WHEN age < 1825 THEN '3: 1 to under 5 years' "
    "ELSE '4: 5 years or more, since base date' END"
)


def run(ctx: Context) -> Section:
    s = Section("status", "Status semantics",
                "Shows what the two-valued status hides, and how much of the open total is old backlog.")

    _, rows = ctx.query(
        "SELECT violationstatus, currentstatusid, currentstatus, COUNT(*), SUM(class='A'), SUM(class='B'), "
        "SUM(class='C'), SUM(class='I') FROM v GROUP BY 1, 2, 3 ORDER BY 1, 4 DESC")
    totals = {}
    for row in rows:
        totals[row[0]] = totals.get(row[0], 0) + row[3]
    s.add(Table("detailed_status", "Detailed current status within open and closed",
                ["status", "status_id", "current_status", "records", "pct_of_status", "a", "b", "c", "i"],
                [[r[0], r[1], r[2], r[3], pct(r[3], totals[r[0]]), *r[4:]] for r in rows], max_rows=60))
    ambiguous = ctx.scalar(
        "SELECT COUNT(*) FROM (SELECT currentstatusid FROM v GROUP BY 1 HAVING COUNT(DISTINCT currentstatus) > 1)")
    both_sides = ctx.scalar(
        "SELECT COUNT(*) FROM (SELECT currentstatusid FROM v GROUP BY 1 HAVING COUNT(DISTINCT violationstatus) > 1)")
    s.facts.update(status_ids_with_more_than_one_label=ambiguous, status_ids_on_both_open_and_closed=both_sides)
    s.notes.append(f"Detailed statuses that appear under both Open and Close: {both_sides}. "
                   "The detailed status alone does not determine the open/closed flag.")

    _, rows = ctx.query(
        "SELECT boroid, SUM(violationstatus='Close'), SUM(currentstatus='VIOLATION DISMISSED'), "
        "SUM(currentstatus='VIOLATION CLOSED') FROM v GROUP BY 1 ORDER BY 1")
    body = [[BOROUGHS[b], closed, dismissed, pct(dismissed, closed), plain, pct(plain, closed)]
            for b, closed, dismissed, plain in rows]
    s.add(Table("closed_composition", "How closed records were closed, by borough",
                ["borough", "closed", "dismissed", "dismissed_pct", "violation_closed", "violation_closed_pct"], body))
    s.facts["dismissed_pct_of_closed"] = pct(sum(r[2] for r in body), sum(r[1] for r in body))

    _, rows = ctx.query(
        f"SELECT band, class, COUNT(*) FROM (SELECT class, {AGE_BAND} band FROM "
        "(SELECT class, inspectiondate, julianday(:snap) - julianday(inspectiondate) age FROM v "
        "WHERE violationstatus='Open')) GROUP BY 1, 2", ctx.dates)
    columns, body = pivot([(band, cls, n) for band, cls, n in rows], "age_of_open_record")
    class_totals = [sum(r[i] for r in body) for i in range(1, len(columns))]
    for r in body:
        r.append(sum(r[1:]))
    grand = sum(class_totals)
    body_pct = [[r[0]] + [pct(r[i], class_totals[i - 1], 1) for i in range(1, len(columns))] + [pct(r[-1], grand, 1)]
                for r in body]
    s.add(Table("open_by_age", "Open records by age band and class (counts)", columns + ["all"], body))
    s.add(Table("open_by_age_pct", "Open records by age band and class (percent of each class)",
                columns + ["all"], body_pct))
    s.facts["open_records"] = grand
    s.facts["open_age_pct_all_classes"] = {r[0]: r[-1] for r in body_pct}
    s.facts["open_age_pct_class_c"] = {r[0]: r[columns.index("C")] for r in body_pct}

    _, rows = ctx.query(
        "SELECT class, SUM(violationstatus='Open'), SUM(violationstatus='Open' AND certifieddate IS NOT NULL), "
        "SUM(rentimpairing='Y'), SUM(rentimpairing='Y' AND violationstatus='Open') FROM v GROUP BY 1 ORDER BY 1")
    s.add(Table("certified_but_open", "Open records that carry a certification date; rent-impairing flag",
                ["class", "open", "open_with_certified_date", "pct_of_open", "rent_impairing", "rent_impairing_open"],
                [[c, o, cert, pct(cert, o), ri, rio] for c, o, cert, ri, rio in rows],
                note="An owner certification on an open record means 'open' is not the same as 'no action recorded'."))
    return s
