"""Date semantics: completeness, plausibility and ordering of every date field."""
from __future__ import annotations

from ..config import DATE_FIELDS
from ..report import Context, Section, Table, pivot, pct

EARLIEST_PLAUSIBLE = "1960-01-01"
LAG_BUCKETS = (
    "CASE WHEN d < 0 THEN '0: before inspection' WHEN d = 0 THEN '1: same day' "
    "WHEN d <= 7 THEN '2: 1-7 days' WHEN d <= 30 THEN '3: 8-30 days' "
    "WHEN d <= 365 THEN '4: 31-365 days' ELSE '5: over 1 year' END"
)


def run(ctx: Context) -> Section:
    s = Section("dates", "Date semantics",
                "Decides which date can serve as the age basis, and explains dates that look out of order.")

    expressions = []
    for f in DATE_FIELDS:
        expressions += [f"COUNT({f})", f"SUM({f} < '{EARLIEST_PLAUSIBLE}')", f"SUM({f} > :snap)",
                        f"MIN({f})", f"MAX({f})"]
    _, (flat,) = ctx.query("SELECT COUNT(*), " + ", ".join(expressions) + " FROM v", {"snap": ctx.snapshot})
    total, flat = flat[0], flat[1:]
    body = []
    for i, f in enumerate(DATE_FIELDS):
        present, early, late, low, high = flat[i * 5: i * 5 + 5]
        body.append([f, present, total - present, pct(total - present, total), early or 0, late or 0, low, high])
    s.add(Table("field_profile", "Each date field",
                ["field", "present", "missing", "missing_pct", f"before_{EARLIEST_PLAUSIBLE}",
                 "after_snapshot", "min", "max"], body,
                note="Deadlines (certify-by, correct-by) can legitimately fall after the snapshot."))
    s.facts["missing_pct"] = {row[0]: row[3] for row in body}

    order_checks = {
        "approved before inspection": "approveddate < inspectiondate",
        "notice issued before inspection": "novissueddate < inspectiondate",
        "notice issued before approval": "novissueddate < approveddate",
        "status date before inspection": "currentstatusdate < inspectiondate",
        "certified before inspection": "certifieddate < inspectiondate",
        "status date after snapshot": "currentstatusdate > :snap",
        "inspection after snapshot": "inspectiondate > :snap",
    }
    _, (counts,) = ctx.query("SELECT " + ", ".join(f"SUM({e})" for e in order_checks.values()) + " FROM v",
                             {"snap": ctx.snapshot})
    s.add(Table("ordering", "Records whose dates are out of the expected order",
                ["check", "records", "pct_of_all"],
                [[name, n or 0, pct(n or 0, total, 3)] for name, n in zip(order_checks, counts)]))

    _, rows = ctx.query(
        f"SELECT COALESCE(novtype, '(no notice)') t, {LAG_BUCKETS} bucket, COUNT(*) FROM "
        "(SELECT novtype, CAST(julianday(novissueddate) - julianday(inspectiondate) AS INTEGER) d FROM v "
        "WHERE novissueddate IS NOT NULL) GROUP BY 1, 2")
    columns, body = pivot([(bucket, t, n) for t, bucket, n in rows], "issue_date_minus_inspection_date")
    s.add(Table("issue_lag_by_notice_type", "Days from inspection to notice issue date, by notice type", columns, body,
                note="A reissued notice carries the date of the reissue, so its issue date says little about when the condition was seen."))

    _, rows = ctx.query(
        f"SELECT CASE WHEN inspectiondate < :base THEN 'inspected before base' ELSE 'inspected since base' END era, "
        f"{LAG_BUCKETS} bucket, COUNT(*) FROM (SELECT inspectiondate, "
        "CAST(julianday(approveddate) - julianday(inspectiondate) AS INTEGER) d FROM v) GROUP BY 1, 2",
        {"base": ctx.base})
    columns, body = pivot([(bucket, era, n) for era, bucket, n in rows], "approved_date_minus_inspection_date")
    s.add(Table("approval_lag_by_era", "Days from inspection to approval", columns, body))

    _, rows = ctx.query(
        "SELECT class, violationstatus, COUNT(*), SUM(novissueddate IS NULL) FROM v GROUP BY 1, 2 ORDER BY 1, 2")
    s.add(Table("missing_issue_date", "Missing notice issue date by class and status",
                ["class", "status", "records", "missing_issue_date", "missing_pct"],
                [[c, st, n, m, pct(m, n)] for c, st, n, m in rows],
                note="Shows whether 'issue date unavailable' is a data-quality problem or simply Class I."))
    missing_total = sum(r[3] for r in rows)
    s.facts["missing_issue_date_total"] = missing_total
    s.facts["missing_issue_date_class_i_pct"] = pct(sum(r[3] for r in rows if r[0] == "I"), missing_total)

    s.add(ctx.table(
        "earliest_issue_dates", "The ten earliest notice issue dates",
        "SELECT violationid, boroid, class, inspectiondate, approveddate, novissueddate, novtype, "
        "violationstatus, currentstatusdate FROM v WHERE novissueddate IS NOT NULL "
        "ORDER BY novissueddate LIMIT 10"))
    s.add(ctx.table(
        "implausible_status_dates", "Status dates before 1960 or after the snapshot (first 20)",
        "SELECT violationid, boroid, class, inspectiondate, currentstatus, currentstatusdate FROM v "
        f"WHERE currentstatusdate < '{EARLIEST_PLAUSIBLE}' OR currentstatusdate > :snap "
        "ORDER BY currentstatusdate LIMIT 20", {"snap": ctx.snapshot}))
    return s
