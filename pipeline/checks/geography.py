"""Geography: can every eligible building, including those with no records, be placed in an area?

The building file has no neighborhood field and no coordinates. Violation
records carry a neighborhood name, a census tract and a community district.
This section tests each route to a neighborhood (2020 NTA) and to a community
district against the Department of City Planning reference files.
"""
from __future__ import annotations

import csv
import json

from ..config import BOROUGHS
from ..report import Context, Section, Table, pct

GEO_FIELDS = ["latitude", "nta", "censustract", "communityboard", "councildistrict", "bin", "bbl"]
NAME_LIMIT = 50  # the violation file cuts neighborhood names at 50 characters
ELIGIBLE = "b.recordstatus = 'Active' AND b.lifecycle = 'Building' AND b.legalclassa >= 3"


def load_tracts(ctx: Context) -> dict:
    """(borough code, six-digit 2020 tract) -> neighborhood name."""
    with (ctx.reference_dir / "tract2020_to_nta2020.csv").open(encoding="utf-8", newline="") as handle:
        return {(int(r["borocode"]), r["ct2020"]): r["ntaname"] for r in csv.DictReader(handle)}


def tract_readings(tract: str | None) -> list:
    """Possible six-digit readings of a tract written without its decimal point.

    '231' could be tract 231 (023100) and '4003' could be 40.03 (004003), so both
    the zero-padded reading and the reading with an implied '00' suffix are tried.
    """
    text = (tract or "").strip()
    if not text.isdigit() or len(text) > 6:
        return []
    readings = [text.zfill(6)]
    if len(text) <= 4:
        readings.append((text + "00").zfill(6))
    return readings


def same_name(reference_name: str, recorded: str) -> bool:
    return reference_name[:NAME_LIMIT].strip() == recorded[:NAME_LIMIT].strip()


def run(ctx: Context) -> Section:
    s = Section("geography", "Geography",
                "Decides whether neighborhoods (2020 NTAs) or community districts are the defensible unit for rates.")
    tracts = load_tracts(ctx)
    nta_names = set(tracts.values())
    districts = {int(f["properties"]["boro_cd"])
                 for f in json.loads((ctx.reference_dir / "community_districts.geojson").read_text())["features"]}

    _, rows = ctx.query(
        "SELECT boroid, COUNT(*), " + ", ".join(f"SUM({f} IS NULL)" for f in GEO_FIELDS) +
        ", SUM(latitude NOT BETWEEN 40.45 AND 40.95 OR longitude NOT BETWEEN -74.30 AND -73.65) "
        "FROM v GROUP BY 1 ORDER BY 1")
    s.add(Table("field_coverage", "Violation records missing each geographic field (percent)",
                ["borough", "records"] + [f"{f}_missing_pct" for f in GEO_FIELDS] + ["coordinates_outside_city"],
                [[BOROUGHS[r[0]], r[1]] + [pct(m, r[1], 3) for m in r[2:-1]] + [r[-1] or 0] for r in rows]))
    total = sum(r[1] for r in rows)
    s.facts["records_missing_nta_pct"] = pct(sum(r[3] for r in rows), total, 3)

    # Neighborhood names against the 2020 reference.
    _, rows = ctx.query("SELECT nta, COUNT(*) FROM v WHERE nta IS NOT NULL GROUP BY 1")
    exact = [(name, n) for name, n in rows if name in nta_names]
    cut = [(name, n) for name, n in rows if name not in nta_names
           and sum(1 for ref in nta_names if same_name(ref, name)) == 1]
    unresolved = [(name, n) for name, n in rows if name not in nta_names and (name, n) not in cut]
    named = sum(n for _, n in rows)
    s.add(Table("nta_names", "Neighborhood names on violation records against the 2020 NTA list",
                ["result", "distinct_names", "records", "records_pct"],
                [["exact 2020 name", len(exact), sum(n for _, n in exact), pct(sum(n for _, n in exact), named, 3)],
                 [f"cut at {NAME_LIMIT} characters, one possible 2020 name", len(cut), sum(n for _, n in cut),
                  pct(sum(n for _, n in cut), named, 3)],
                 ["no 2020 match", len(unresolved), sum(n for _, n in unresolved),
                  pct(sum(n for _, n in unresolved), named, 3)]],
                note=f"The reference lists {len(nta_names)} neighborhoods. The file's documentation describes codes "
                     "such as 'BX31'; the field actually holds names."))
    s.add(Table("nta_unresolved", "Neighborhood names with no 2020 match", ["name", "records"],
                sorted(unresolved, key=lambda r: -r[1])[:20]))
    s.facts.update(nta_distinct_names=len(rows), nta_names_cut=len(cut), nta_names_unresolved=len(unresolved))

    # One row per building and distinct geography, then the most frequent per building.
    ctx.db.execute(
        "CREATE TEMP TABLE bg AS SELECT buildingid, MIN(boroid) boroid, nta, censustract, communityboard, "
        "COUNT(*) n FROM v GROUP BY buildingid, nta, censustract, communityboard")
    ctx.db.execute(
        "CREATE TEMP TABLE bmode AS SELECT buildingid, boroid, nta, censustract, communityboard, MAX(n) n "
        "FROM bg WHERE nta IS NOT NULL GROUP BY buildingid")
    ctx.db.execute("CREATE INDEX bmode_id ON bmode(buildingid)")
    with_records = ctx.scalar("SELECT COUNT(DISTINCT buildingid) FROM bg")
    several = {
        f: ctx.scalar(f"SELECT COUNT(*) FROM (SELECT buildingid FROM bg WHERE {f} IS NOT NULL "
                      f"GROUP BY 1 HAVING COUNT(DISTINCT {f}) > 1)")
        for f in ("nta", "censustract", "communityboard")
    }
    without_nta = with_records - ctx.scalar("SELECT COUNT(*) FROM bmode")
    s.facts.update(buildings_with_records=with_records, buildings_with_several_values=several,
                   buildings_with_records_but_no_nta=without_nta)
    s.notes.append(
        f"Of {with_records:,} buildings with records, {several['nta']:,} carry more than one neighborhood name, "
        f"{several['censustract']:,} more than one tract and {several['communityboard']:,} more than one community "
        f"district; {without_nta:,} have no neighborhood on any record.")

    # How are tracts written on violation records? Test both readings against the recorded neighborhood.
    _, rows = ctx.query(
        "SELECT boroid, censustract, nta, SUM(n) FROM bg WHERE nta IS NOT NULL AND censustract IS NOT NULL GROUP BY 1, 2, 3")
    tally: dict = {}
    for boro, tract, name, n in rows:
        readings = tract_readings(tract)
        valid = [r for r in readings if (boro, r) in tracts]
        agree = [r for r in valid if same_name(tracts[(boro, r)], name)]
        if agree and agree[0] == readings[0]:
            label = "1: zero-padded reading is a 2020 tract in the recorded neighborhood"
        elif agree:
            label = "2: reading with implied '00' is a 2020 tract in the recorded neighborhood"
        elif valid:
            label = "3: a valid 2020 tract, but in a different neighborhood"
        else:
            label = "4: not a 2020 tract under either reading"
        combos, records = tally.get(label, (0, 0))
        tally[label] = (combos + 1, records + n)
    records_total = sum(r for _, r in tally.values())
    s.add(Table("violation_tract_reading", "Census tracts on violation records, checked against their own neighborhood",
                ["result", "distinct_tract_and_name_pairs", "records", "records_pct"],
                [[label, c, r, pct(r, records_total, 3)] for label, (c, r) in sorted(tally.items())],
                note="High agreement in rows 1 and 2 means the tracts are 2020 tracts and can be read reliably."))
    s.facts["violation_tracts_consistent_with_2020_pct"] = pct(
        sum(r for label, (_, r) in tally.items() if label[0] in "12"), records_total, 3)

    # The building file: can eligible buildings be placed without relying on violation records?
    _, rows = ctx.query(
        "SELECT b.buildingid, b.boroid, b.censustract, b.communityboard, b.legalclassa, m.nta, m.communityboard "
        f"FROM buildings b LEFT JOIN bmode m USING (buildingid) WHERE {ELIGIBLE}")
    route, tract_check, district, final = {}, {}, {}, {}

    def bump(counter: dict, label: str, units: int) -> None:
        buildings, total_units = counter.get(label, (0, 0))
        counter[label] = (buildings + 1, total_units + units)

    for _, boro, tract, board, units, recorded_nta, recorded_board in rows:
        names = {tracts[(boro, r)] for r in tract_readings(tract) if (boro, r) in tracts}
        if not tract:
            tract_label = "4: tract missing"
        elif len(names) == 1:
            tract_label = "1: exactly one 2020 neighborhood"
        elif len(names) > 1:
            tract_label = "2: two readings, two neighborhoods"
        else:
            tract_label = "3: not a 2020 tract under either reading"
        bump(route, tract_label, units)
        if recorded_nta:
            if any(same_name(name, recorded_nta) for name in names):
                bump(tract_check, "building-file tract agrees with neighborhood on its violation records", units)
            elif names:
                bump(tract_check, "building-file tract points to a different neighborhood", units)
            else:
                bump(tract_check, "building-file tract unusable", units)
        code = boro * 100 + board if board else None
        if code not in districts:
            bump(district, "3: community district missing or not a real district", units)
        elif recorded_board is None:
            bump(district, "2: valid district, no violation record to compare", units)
        elif str(recorded_board).strip() == str(board):
            bump(district, "1: valid district, agrees with violation records", units)
        else:
            bump(district, "4: valid district, disagrees with violation records", units)
        if recorded_nta:
            bump(final, "1: neighborhood from its own violation records", units)
        elif len(names) == 1:
            bump(final, "2: neighborhood from building-file tract only", units)
        else:
            bump(final, "3: cannot be placed in a neighborhood", units)

    def as_table(name: str, title: str, counter: dict, note: str = "") -> Table:
        buildings = sum(b for b, _ in counter.values())
        units = sum(u for _, u in counter.values())
        return Table(name, title, ["result", "buildings", "buildings_pct", "apartments", "apartments_pct"],
                     [[label, b, pct(b, buildings), u, pct(u, units)] for label, (b, u) in sorted(counter.items())],
                     note=note)

    s.add(as_table("building_tract_route", "Eligible buildings: neighborhood from the building file's own tract", route,
                   "Eligible = active buildings with 3+ apartments. This route covers buildings with no violation record."))
    s.add(as_table("building_tract_check", "Eligible buildings with records: does the building-file tract agree?", tract_check,
                   "Tests the undocumented tract vintage in the building file against an independent source."))
    s.add(as_table("neighborhood_assignment", "Eligible buildings: best available neighborhood assignment", final))
    s.add(as_table("community_district", "Eligible buildings: community district from the building file", district))
    units = sum(u for _, u in final.values())
    s.facts["eligible_apartments_unplaceable_in_neighborhood_pct"] = pct(
        final.get("3: cannot be placed in a neighborhood", (0, 0))[1], units)
    s.facts["eligible_apartments_with_valid_community_district_pct"] = pct(
        sum(u for label, (_, u) in district.items() if label[0] != "3"), units)
    return s
