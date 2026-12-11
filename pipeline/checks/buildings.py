"""Building file: what population it describes and how usable its unit counts are."""
from __future__ import annotations

from ..config import BOROUGHS
from ..report import Context, Section, Table, pct

# "Eligible stock" candidates all start from active records whose life cycle is "Building".
ACTIVE = "recordstatus = 'Active' AND lifecycle = 'Building'"
SIZE_BAND = (
    "CASE WHEN legalclassa IS NULL THEN '0: missing' WHEN legalclassa = 0 THEN '1: zero' "
    "WHEN legalclassa <= 2 THEN '2: 1-2' WHEN legalclassa <= 5 THEN '3: 3-5' WHEN legalclassa <= 9 THEN '4: 6-9' "
    "WHEN legalclassa <= 19 THEN '5: 10-19' WHEN legalclassa <= 49 THEN '6: 20-49' "
    "WHEN legalclassa <= 99 THEN '7: 50-99' ELSE '8: 100+' END"
)


def run(ctx: Context) -> Section:
    s = Section("buildings", "Building file",
                "Profiles Buildings Subject to HPD Jurisdiction. legalclassa is the number of apartments; "
                "legalclassb is the number of rooms without private bath and kitchen. They are different units "
                "and are not added together.")

    s.add(ctx.table("status_by_lifecycle", "Record status by life cycle",
                    "SELECT recordstatus, lifecycle, COUNT(*) buildings, SUM(legalclassa) apartments "
                    "FROM buildings GROUP BY 1, 2 ORDER BY 1, 3 DESC"))
    s.facts["building_rows"] = ctx.scalar("SELECT COUNT(*) FROM buildings")
    s.facts["duplicate_building_ids"] = ctx.scalar(
        "SELECT COUNT(*) FROM (SELECT buildingid FROM buildings GROUP BY 1 HAVING COUNT(*) > 1)")

    _, rows = ctx.query(
        f"SELECT {SIZE_BAND} band, COUNT(*), SUM(legalclassa), SUM(COALESCE(legalclassb, 0)), "
        "SUM(COALESCE(legalclassb, 0) > 0), SUM(registrationid > 0), SUM(managementprogram = 'NYCHA') "
        f"FROM buildings WHERE {ACTIVE} GROUP BY 1 ORDER BY 1")
    buildings_total = sum(r[1] for r in rows)
    units_total = sum(r[2] or 0 for r in rows)
    s.add(Table("size_bands", "Active buildings by number of apartments (legalclassa)",
                ["apartments", "buildings", "buildings_pct", "apartment_units", "units_pct", "class_b_rooms",
                 "buildings_with_class_b_rooms", "registered_pct", "nycha_buildings"],
                [[band, n, pct(n, buildings_total), units, pct(units or 0, units_total), rooms, with_rooms,
                  pct(registered, n, 1), nycha] for band, n, units, rooms, with_rooms, registered, nycha in rows],
                note="registered_pct is the share with a registration ID. Low registration among 1-2 unit homes "
                     "means they enter the file through contact with HPD, not through a census of housing."))
    s.facts.update(active_buildings=buildings_total, active_apartment_units=units_total)
    for band, n, units, *_rest, registered, _nycha in rows:
        s.facts[f"registered_pct[{band}]"] = pct(registered, n, 1)

    _, ((rooms_only, rooms_only_rooms),) = ctx.query(
        f"SELECT COUNT(*), SUM(legalclassb) FROM buildings WHERE {ACTIVE} "
        "AND COALESCE(legalclassa, 0) = 0 AND legalclassb > 0")
    s.facts.update(active_buildings_with_rooms_but_no_apartments=rooms_only, rooms_in_those_buildings=rooms_only_rooms)
    s.notes.append(f"{rooms_only:,} active buildings have rooms (legalclassb) but no apartments; "
                   f"they hold {rooms_only_rooms:,} rooms. A per-apartment rate is undefined for them.")

    _, rows = ctx.query(
        f"SELECT boroid, COUNT(*), SUM(legalclassa >= 3), SUM(legalclassa), "
        f"SUM(CASE WHEN legalclassa >= 3 THEN legalclassa END) FROM buildings WHERE {ACTIVE} GROUP BY 1 ORDER BY 1")
    s.add(Table("by_borough", "Active buildings and apartments by borough",
                ["borough", "buildings", "buildings_3plus", "apartments", "apartments_in_3plus",
                 "pct_of_apartments_in_3plus"],
                [[BOROUGHS[b], n, n3, units, units3, pct(units3, units, 1)] for b, n, n3, units, units3 in rows]))

    s.add(ctx.table(
        "management_program", "Management program (active buildings)",
        f"SELECT managementprogram, COUNT(*) buildings, SUM(legalclassa) apartments, "
        f"SUM(legalclassa >= 3) buildings_3plus FROM buildings WHERE {ACTIVE} GROUP BY 1 ORDER BY 2 DESC"))
    s.add(ctx.table(
        "dob_class", "Building class (active buildings), by apartments",
        f"SELECT COALESCE(dobbuildingclass, '(blank)') building_class, COUNT(*) buildings, SUM(legalclassa) apartments "
        f"FROM buildings WHERE {ACTIVE} GROUP BY 1 ORDER BY 3 DESC LIMIT 20"))

    _, ((lots, buildings_on_shared, largest),) = ctx.query(
        f"SELECT COUNT(*), SUM(n), MAX(n) FROM (SELECT COUNT(*) n FROM buildings WHERE {ACTIVE} AND block > 0 "
        "GROUP BY boroid, block, lot HAVING COUNT(*) > 1)")
    s.facts.update(tax_lots_with_several_buildings=lots, buildings_on_shared_lots=buildings_on_shared,
                   most_buildings_on_one_lot=largest)
    s.notes.append(f"{lots:,} tax lots hold more than one active building ({buildings_on_shared:,} buildings; "
                   f"up to {largest} on one lot). Joining by lot instead of building ID would merge them.")
    return s
