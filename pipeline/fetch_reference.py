"""Download the small reference files the audit depends on.

Usage:  python3 -m pipeline.fetch_reference

Each file is saved under ``reference/`` and listed in ``reference/SOURCES.md``
with its URL, retrieval time and SHA-256. Existing files are kept unless
``--refresh`` is given, so results stay tied to the copies already recorded.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import re
import urllib.request
from datetime import datetime, timezone

from . import config

OPEN_DATA = "https://data.cityofnewyork.us"
SOURCES = [
    {
        "file": "HPD_Code_Violations_Data_Dictionary.xlsx",
        "url": f"{OPEN_DATA}/api/views/wvxf-dwi5/files/de45a113-0a6f-413f-aaaf-d3106793366f"
               "?download=true&filename=HPD_Code_Violations_Data_Dictionary.xlsx",
        "what": "Official data dictionary for Housing Maintenance Code Violations (wvxf-dwi5). HPD.",
    },
    {
        "file": "HPD_Building_Open_Data.pdf",
        "url": f"{OPEN_DATA}/api/views/kj4p-ruqc/files/c8bfaa8d-0b3d-40c5-bf6c-ae4a133dc871"
               "?download=true&filename=HPD%20Building%20Open%20Data.pdf",
        "what": "Official documentation for Buildings Subject to HPD Jurisdiction (kj4p-ruqc). HPD.",
    },
    {
        "file": "nta2020.geojson",
        "url": f"{OPEN_DATA}/resource/9nt8-h7nd.geojson?$limit=5000",
        "what": "2020 Neighborhood Tabulation Area boundaries (9nt8-h7nd). Department of City Planning.",
    },
    {
        "file": "tract2020_to_nta2020.csv",
        "url": f"{OPEN_DATA}/resource/hm78-6dwm.csv?$limit=5000",
        "what": "2020 Census Tracts to 2020 NTAs and CDTAs Equivalency (hm78-6dwm). Department of City Planning.",
    },
    {
        "file": "community_districts.geojson",
        "url": f"{OPEN_DATA}/resource/5crt-au7u.geojson?$limit=5000",
        "what": "Community District boundaries (5crt-au7u). Department of City Planning.",
    },
    {
        "file": "order_numbers_unofficial.csv",
        "url": "https://hpdfiling.nyc/hpd-online-glossary-reference-book/",
        "what": "Order-number descriptions transcribed from HPDOnline's glossary by a third party. "
                "NOT an official file and possibly out of date; used only as a cross-check "
                "against descriptions found in the violation records themselves.",
        "transform": "order_table",
    },
]


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "HPD-Research-Audit/1.0"})
    with urllib.request.urlopen(request, timeout=180) as response:
        return response.read()


def order_table(page: bytes) -> bytes:
    """Extract (order number, description) pairs from the glossary page's HTML table."""
    text = page.decode("utf-8", errors="replace")
    cells = re.findall(r"<tr[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>\s*</tr>", text, flags=re.S)
    rows = []
    for code, description in cells:
        code = re.sub(r"<[^>]+>", "", code).strip()
        description = html.unescape(re.sub(r"<[^>]+>", "", description)).strip()
        # Order descriptions cite a section of law; other tables on the page do not.
        if code.isdigit() and "§" in description:
            rows.append((code, " ".join(description.split())))
    if len(rows) < 100:
        raise ValueError(f"Glossary page layout changed: only {len(rows)} order rows found")
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["ordernumber", "description"])
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="download again even if the file exists")
    args = parser.parse_args()
    config.REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
    log = config.REFERENCE_DIR / "SOURCES.md"
    known = log.read_text(encoding="utf-8") if log.exists() else (
        "# Reference files\n\nSmall external files used by the audit. "
        "Regenerate with `python3 -m pipeline.fetch_reference`.\n"
    )
    for source in SOURCES:
        target = config.REFERENCE_DIR / source["file"]
        if target.exists() and not args.refresh:
            print(f"kept      {source['file']}")
            continue
        data = download(source["url"])
        if source.get("transform") == "order_table":
            data = order_table(data)
        target.write_bytes(data)
        known += (
            f"\n## {source['file']}\n\n- {source['what']}\n- URL: <{source['url']}>\n"
            f"- Retrieved (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n"
            f"- Bytes: {len(data):,}\n- SHA-256: `{hashlib.sha256(data).hexdigest()}`\n"
        )
        print(f"fetched   {source['file']}  {len(data):,} bytes")
    log.write_text(known, encoding="utf-8")


if __name__ == "__main__":
    main()
