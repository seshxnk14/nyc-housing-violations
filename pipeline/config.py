"""Shared constants and paths for the preparation pipeline."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]

# Default inputs (override on the command line).
DEFAULT_VIOLATIONS_DIR = ROOT.parent / "hpd_violations_download"
DEFAULT_BUILDINGS_CSV = (
    Path.home() / "Downloads" / "Buildings_Subject_to_HPD_Jurisdiction_20261130.csv"
)

# Generated outputs.
STAGED_DIR = ROOT / "data" / "staged"
STAGED_DB = STAGED_DIR / "hpd.sqlite"
RAW_MANIFEST = STAGED_DIR / "raw_manifest.json"
REFERENCE_DIR = ROOT / "reference"
AUDIT_DIR = ROOT / "reports" / "audit"

BOROUGHS = {1: "Manhattan", 2: "Bronx", 3: "Brooklyn", 4: "Queens", 5: "Staten Island"}

# HPD documents the violation file as "all violations open as of October 1, 2012"
# plus everything issued since. Earlier records are survivors, not a history.
COVERAGE_BASE_DATE = "2012-10-01"

LOCAL_TZ = ZoneInfo("America/New_York")

# The 41 fields published in dataset wvxf-dwi5, split by where they are staged.
DATE_FIELDS = [
    "inspectiondate",
    "approveddate",
    "originalcertifybydate",
    "originalcorrectbydate",
    "newcertifybydate",
    "newcorrectbydate",
    "certifieddate",
    "novissueddate",
    "currentstatusdate",
]
INTEGER_FIELDS = [
    "violationid",
    "buildingid",
    "registrationid",
    "boroid",
    "novid",
    "currentstatusid",
]
REAL_FIELDS = ["latitude", "longitude"]
SHORT_TEXT_FIELDS = [
    "class",
    "ordernumber",
    "currentstatus",
    "novtype",
    "violationstatus",
    "rentimpairing",
    "apartment",
    "story",
    "block",
    "lot",
    "zip",
    "communityboard",
    "councildistrict",
    "censustract",
    "bin",
    "bbl",
    "nta",
]
# Long or rarely aggregated text lives in a side table so analytical scans stay narrow.
LONG_TEXT_FIELDS = [
    "boro",
    "housenumber",
    "lowhousenumber",
    "highhousenumber",
    "streetname",
    "streetcode",
    "novdescription",
]
FACT_FIELDS = INTEGER_FIELDS + SHORT_TEXT_FIELDS + DATE_FIELDS + REAL_FIELDS
ALL_SOURCE_FIELDS = FACT_FIELDS + LONG_TEXT_FIELDS
assert len(ALL_SOURCE_FIELDS) == 41, "wvxf-dwi5 publishes 41 fields"

BUILDING_INTEGER_FIELDS = [
    "buildingid",
    "boroid",
    "block",
    "lot",
    "bin",
    "communityboard",
    "dobbuildingclassid",
    "legalstories",
    "legalclassa",
    "legalclassb",
    "registrationid",
    "recordstatusid",
]
BUILDING_TEXT_FIELDS = [
    "boro",
    "housenumber",
    "lowhousenumber",
    "highhousenumber",
    "streetname",
    "zip",
    "censustract",
    "managementprogram",
    "dobbuildingclass",
    "lifecycle",
    "recordstatus",
]
BUILDING_FIELDS = BUILDING_INTEGER_FIELDS + BUILDING_TEXT_FIELDS


def snapshot_date(violations_dir: Path) -> str:
    """Return the snapshot date (ISO) as the local calendar date the download began.

    Ages and windows are measured against this date, never against the day the
    database happens to be rebuilt.
    """
    manifest = json.loads((violations_dir / "manifest.json").read_text(encoding="utf-8"))
    started = datetime.fromisoformat(manifest["started_utc"])
    return started.astimezone(LOCAL_TZ).date().isoformat()
