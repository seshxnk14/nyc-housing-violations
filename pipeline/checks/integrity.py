"""Integrity: did the staged data arrive complete, unique and internally consistent?"""
from __future__ import annotations

from ..config import BOROUGHS
from ..report import Context, Section, Table

ID_GAP_THRESHOLD = 30_000_000  # ids jump from about 19.5M to about 80.4M


def run(ctx: Context) -> Section:
    s = Section("integrity", "Integrity", "Row counts, identifiers and basic consistency of the staged violation records.")
    expected = ctx.staging_summary["violations"]["download_manifest"]["expected_rows_by_borough"]

    _, rows = ctx.query(
        "SELECT boroid, COUNT(*), COUNT(DISTINCT buildingid), MIN(violationid), MAX(violationid) "
        "FROM v GROUP BY boroid ORDER BY boroid"
    )
    body = [
        [BOROUGHS.get(b, b), n, expected.get(str(b)), n == expected.get(str(b)), buildings, low, high]
        for b, n, buildings, low, high in rows
    ]
    s.add(Table("rows_by_borough", "Rows by borough against the download manifest",
                ["borough", "staged_rows", "manifest_rows", "match", "buildings_with_records",
                 "min_violationid", "max_violationid"], body))
    s.facts["rows"] = sum(r[1] for r in body)
    s.facts["all_boroughs_match_manifest"] = all(r[3] for r in body)

    duplicates = ctx.scalar(
        "SELECT COUNT(*) FROM (SELECT violationid FROM v GROUP BY violationid HAVING COUNT(*) > 1)"
    )
    s.facts["duplicate_violation_ids"] = duplicates
    s.notes.append(f"Duplicate violation IDs across all boroughs: {duplicates:,}.")

    key_fields = ["violationid", "buildingid", "boroid", "class", "inspectiondate", "ordernumber",
                  "currentstatusid", "currentstatus", "violationstatus", "currentstatusdate"]
    _, (nulls,) = ctx.query("SELECT " + ", ".join(f"SUM({f} IS NULL)" for f in key_fields) + " FROM v")
    s.add(Table("null_keys", "Missing values in fields every record should carry",
                ["field", "missing"], [[f, n] for f, n in zip(key_fields, nulls)]))

    s.add(ctx.table("class_by_status", "Class by recorded status (all values present in the data)",
                    "SELECT class, violationstatus, COUNT(*) records FROM v GROUP BY 1, 2 ORDER BY 1, 2"))

    multi_borough = ctx.scalar(
        "SELECT COUNT(*) FROM (SELECT buildingid FROM v GROUP BY buildingid HAVING COUNT(DISTINCT boroid) > 1)"
    )
    _, ((bbl_present, bbl_wrong_boro, bbl_bad_length),) = ctx.query(
        "SELECT SUM(bbl IS NOT NULL), SUM(bbl IS NOT NULL AND substr(bbl, 1, 1) <> CAST(boroid AS TEXT)), "
        "SUM(bbl IS NOT NULL AND length(bbl) <> 10) FROM v"
    )
    s.facts.update(buildings_in_more_than_one_borough=multi_borough, bbl_present=bbl_present,
                   bbl_borough_digit_mismatch=bbl_wrong_boro, bbl_not_ten_digits=bbl_bad_length)
    s.notes.append(f"Building IDs appearing under more than one borough: {multi_borough:,}.")
    s.notes.append(
        f"BBL present on {bbl_present:,} records; first digit disagrees with the borough on "
        f"{bbl_wrong_boro:,}; not ten digits on {bbl_bad_length:,}."
    )

    outliers = ctx.table(
        "id_outliers", f"Records with violation ID above {ID_GAP_THRESHOLD:,}",
        "SELECT violationid, boroid, buildingid, class, inspectiondate, approveddate, novissueddate, "
        "currentstatus, currentstatusdate FROM v WHERE violationid > ? ORDER BY violationid LIMIT 25",
        (ID_GAP_THRESHOLD,),
        note="The downloader paged by ID up to the maximum ID seen at the start; these are the records beyond the main ID range.",
    )
    s.add(outliers)
    s.facts["ids_above_gap"] = ctx.scalar("SELECT COUNT(*) FROM v WHERE violationid > ?", (ID_GAP_THRESHOLD,))
    s.facts["max_id_below_gap"] = ctx.scalar("SELECT MAX(violationid) FROM v WHERE violationid <= ?", (ID_GAP_THRESHOLD,))

    s.add(ctx.table("staging_anomalies", "Values that staging could not convert cleanly",
                    "SELECT field, COUNT(*) records, MIN(raw) example FROM anomalies GROUP BY field",
                    note="Empty means every date was a plain midnight timestamp and every number parsed."))
    s.facts["unexpected_source_fields"] = ctx.staging_summary["violations"]["unexpected_fields"]
    return s
