"""Reissued notices: is "Reissued" a label on one record, or does it create duplicate rows?"""
from __future__ import annotations

from ..report import Context, Section, Table, pct, quantile


def run(ctx: Context) -> Section:
    s = Section("reissues", "Reissued notices",
                "Establishes whether reissued notices inflate counts, and whether exact duplicate rows exist.")

    _, rows = ctx.query(
        "SELECT COALESCE(novtype, '(no notice)'), class, COUNT(*), SUM(violationstatus='Open') "
        "FROM v GROUP BY 1, 2 ORDER BY 1, 2")
    s.add(Table("notice_type", "Notice type by class",
                ["notice_type", "class", "records", "open", "open_pct"],
                [[t, c, n, o, pct(o, n, 1)] for t, c, n, o in rows]))
    reissued = sum(r[2] for r in rows if r[0] == "Reissued")
    s.facts["reissued_records"] = reissued
    s.facts["reissued_open_pct"] = pct(sum(r[3] for r in rows if r[0] == "Reissued"), reissued, 1)

    _, rows = ctx.query(
        "SELECT CASE WHEN inspectiondate < :base THEN 'inspected before base' ELSE 'inspected since base' END, "
        "COUNT(*), SUM(novtype='Reissued') FROM v GROUP BY 1", {"base": ctx.base})
    s.add(Table("reissued_by_era", "Share of records that are reissued, by era",
                ["era", "records", "reissued", "reissued_pct"], [[e, n, r, pct(r, n)] for e, n, r in rows]))

    # Exact duplicates: same building, inspection date, order number, apartment, story
    # and identical description text, under different violation IDs.
    ctx.db.execute(
        "CREATE TEMP TABLE dupgroups AS SELECT v.buildingid, v.inspectiondate, v.ordernumber, "
        "COALESCE(v.apartment, '') apt, COALESCE(v.story, '') st, crc(t.novdescription) h, COUNT(*) n, "
        "SUM(v.novtype='Reissued') reissued, SUM(v.novtype='Original') original, "
        "COUNT(DISTINCT v.novid) novids, SUM(v.violationstatus='Open') nopen, MIN(v.violationid) example "
        "FROM v JOIN vtext t ON t.id = v.id GROUP BY 1, 2, 3, 4, 5, 6 HAVING COUNT(*) > 1")
    _, rows = ctx.query(
        "SELECT CASE WHEN reissued = n THEN 'all reissued' WHEN original = n THEN 'all original' "
        "WHEN reissued > 0 AND original > 0 THEN 'original and reissued mixed' ELSE 'includes records without a notice' END, "
        "COUNT(*), SUM(n), SUM(n) - COUNT(*), SUM(novids > 1), SUM(nopen = n), SUM(nopen = 0), MAX(n) "
        "FROM dupgroups GROUP BY 1 ORDER BY 2 DESC")
    s.add(Table("exact_duplicates", "Groups of records identical in building, date, order, apartment, story and description",
                ["composition", "groups", "records", "surplus_records", "groups_spanning_notices",
                 "groups_all_open", "groups_all_closed", "largest_group"], rows,
                note="'Surplus' is how many records would vanish if each group were counted once. "
                     "Identical text includes the location wording, so these describe the same condition at the same spot."))
    total = ctx.scalar("SELECT COUNT(*) FROM v")
    surplus = sum(r[3] for r in rows)
    s.facts.update(exact_duplicate_groups=sum(r[1] for r in rows), exact_duplicate_surplus_records=surplus,
                   exact_duplicate_surplus_pct=pct(surplus, total, 3),
                   mixed_original_reissued_groups=sum(r[1] for r in rows if r[0].startswith("original and")))
    s.add(ctx.table(
        "duplicate_examples", "Largest exact-duplicate groups (look these up to judge them)",
        "SELECT buildingid, inspectiondate, ordernumber, apt apartment, n records, reissued, original, "
        "novids notices, nopen open, example example_violationid FROM dupgroups ORDER BY n DESC LIMIT 15"))

    _, rows = ctx.query(
        "SELECT n, COUNT(*) FROM (SELECT COUNT(*) n FROM v WHERE novid IS NOT NULL GROUP BY novid) GROUP BY n ORDER BY n")
    sizes = [n for n, groups in rows for _ in range(groups)]
    _, ((multi_building, multi_type),) = ctx.query(
        "SELECT SUM(b > 1), SUM(t > 1) FROM (SELECT COUNT(DISTINCT buildingid) b, COUNT(DISTINCT novtype) t "
        "FROM v WHERE novid IS NOT NULL GROUP BY novid)")
    s.facts.update(notices=len(sizes), records_per_notice_median=quantile(sizes, 0.5),
                   records_per_notice_p90=quantile(sizes, 0.9), records_per_notice_p99=quantile(sizes, 0.99),
                   records_per_notice_max=sizes[-1] if sizes else None,
                   notices_spanning_buildings=multi_building, notices_mixing_types=multi_type)
    s.notes.append(
        f"{len(sizes):,} notices; records per notice: median {quantile(sizes, 0.5)}, 90th percentile "
        f"{quantile(sizes, 0.9)}, 99th {quantile(sizes, 0.99)}, maximum {sizes[-1]:,}. "
        f"Notices spanning more than one building: {multi_building:,}; mixing Original and Reissued: {multi_type:,}.")

    s.add(ctx.table(
        "reissued_sample", "Fifty reissued records for manual review (deterministic sample)",
        "SELECT v.violationid, v.buildingid, v.class, v.inspectiondate, v.novissueddate, v.novid, v.ordernumber, "
        "v.apartment, v.violationstatus, v.currentstatus, v.currentstatusdate, t.novdescription "
        "FROM v JOIN vtext t ON t.id = v.id WHERE v.id IN (SELECT id FROM v WHERE novtype='Reissued' "
        "ORDER BY (violationid * 2654435761) % 1000003 LIMIT 50) ORDER BY v.violationid",
        max_rows=0, note="In the CSV only."))
    return s
