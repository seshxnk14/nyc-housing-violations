#!/usr/bin/env python3
"""Download NYC HPD violations into resumable gzip JSONL batches."""

import argparse
import concurrent.futures
import datetime
import gzip
import json
import os
from pathlib import Path
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://data.cityofnewyork.us/resource/wvxf-dwi5.json"
BOROUGHS = {
    1: "Manhattan",
    2: "Bronx",
    3: "Brooklyn",
    4: "Queens",
    5: "Staten_Island",
}
PRINT_LOCK = threading.Lock()


def log(message):
    with PRINT_LOCK:
        print(message, flush=True)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def query(sql):
    url = API + "?" + urllib.parse.urlencode({"$query": sql})
    headers = {
        "User-Agent": "HPD-Research-Downloader/1.0",
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
    }

    # Optional Socrata app token, if you have one.
    token = os.environ.get("SOCRATA_APP_TOKEN")
    if token:
        headers["X-App-Token"] = token

    for attempt in range(10):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=240) as response:
                body = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                result = json.loads(body)

            if not isinstance(result, list):
                raise RuntimeError(f"Unexpected API response: {result}")
            return result

        except urllib.error.HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504):
                detail = exc.read().decode("utf-8", errors="replace")
                raise RuntimeError(
                    f"API error {exc.code}: {detail[:1500]}"
                ) from exc
            error = str(exc)

        except (urllib.error.URLError, TimeoutError, OSError,
                json.JSONDecodeError, EOFError) as exc:
            error = str(exc)

        if attempt == 9:
            raise RuntimeError(f"Failed after 10 attempts: {error}")

        delay = min(120, 2 ** (attempt + 1)) + random.random()
        log(f"Retrying in {delay:.0f}s: {error}")
        time.sleep(delay)


def atomic_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(path)


def recover(directory):
    """Inspect only the final batch; filenames record completed row counts."""
    files = sorted(directory.glob("batch_*.jsonl.gz"))
    if not files:
        return 0, 0, 0

    # batch_000001_50000.jsonl.gz
    total = sum(int(p.name.split("_")[2].split(".")[0]) for p in files)
    sequence = int(files[-1].name.split("_")[1])

    last_id = 0
    final_count = 0
    with gzip.open(files[-1], "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            last_id = int(row["violationid"])
            final_count += 1

    expected = int(files[-1].name.split("_")[2].split(".")[0])
    if final_count != expected:
        raise RuntimeError(f"Incomplete batch: {files[-1]}")

    return sequence, total, last_id


def download_borough(boro, name, root, batch_size, upper_id, expected):
    directory = root / f"{boro}_{name}"
    directory.mkdir(parents=True, exist_ok=True)

    sequence, total, last_id = recover(directory)
    log(f"{name}: starting after ID {last_id:,}; {total:,} rows saved")

    while True:
        sql = (
            "SELECT * "
            f"WHERE boroid = {boro} "
            f"AND violationid > {last_id} "
            f"AND violationid <= {upper_id} "
            "ORDER BY violationid ASC "
            f"LIMIT {batch_size}"
        )
        rows = query(sql)
        if not rows:
            break

        previous = last_id
        for row in rows:
            current = int(row["violationid"])
            if current <= previous:
                raise RuntimeError(
                    f"{name}: violation IDs are not strictly increasing"
                )
            if int(row["boroid"]) != boro:
                raise RuntimeError(f"{name}: unexpected borough")
            previous = current

        sequence += 1
        target = directory / (
            f"batch_{sequence:06d}_{len(rows)}.jsonl.gz"
        )
        temporary = target.with_suffix(target.suffix + ".tmp")

        # Level 1 favors download/write speed over maximum compression.
        with gzip.open(
            temporary, "wt", encoding="utf-8", compresslevel=1
        ) as output:
            for row in rows:
                output.write(
                    json.dumps(row, ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                )

        # Only completely written batches receive their final filename.
        temporary.replace(target)
        last_id = previous
        total += len(rows)
        log(f"{name}: {total:,} rows saved")

    result = {
        "borough": name,
        "downloaded_rows": total,
        "expected_at_start": expected,
        "count_matches": total == expected,
        "last_violation_id": last_id,
        "finished_utc": now(),
    }
    atomic_json(directory / "summary.json", result)
    log(f"{name}: finished — {total:,} rows; count match: {total == expected}")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="hpd_violations_download")
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=50000)
    args = parser.parse_args()

    if not 1 <= args.workers <= 5:
        parser.error("--workers must be between 1 and 5")
    if not 1 <= args.batch_size <= 50000:
        parser.error("--batch-size must be between 1 and 50000")

    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / "manifest.json"

    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        log("Resuming the existing download.")
    else:
        log("Checking source coverage and maximum violation ID...")
        maximum = query("SELECT max(violationid) AS maximum")
        upper_id = int(maximum[0]["maximum"])

        coverage = query(
            "SELECT boroid, count(*) AS rows "
            f"WHERE violationid <= {upper_id} GROUP BY boroid"
        )
        expected = {}
        for item in coverage:
            borough = int(item.get("boroid") or 0)
            if borough not in BOROUGHS:
                raise RuntimeError(
                    f"Unexpected/missing borough code: {item}. "
                    "Review before downloading."
                )
            expected[str(borough)] = int(item["rows"])

        manifest = {
            "dataset": "wvxf-dwi5",
            "endpoint": API,
            "started_utc": now(),
            "upper_violation_id": upper_id,
            "expected_rows_by_borough": expected,
            "classes": "all",
            "statuses": "all",
            "format": "gzip-compressed JSON Lines",
            "note": (
                "Live-source extraction, not an atomic historical snapshot. "
                "Existing records may change during downloading."
            ),
        }
        atomic_json(manifest_path, manifest)

    start = time.monotonic()
    results = []
    failures = []

    with concurrent.futures.ThreadPoolExecutor(
        max_workers=args.workers
    ) as executor:
        futures = {
            executor.submit(
                download_borough,
                boro,
                name,
                root,
                args.batch_size,
                manifest["upper_violation_id"],
                manifest["expected_rows_by_borough"].get(str(boro), 0),
            ): name
            for boro, name in BOROUGHS.items()
        }

        for future in concurrent.futures.as_completed(futures):
            name = futures[future]
            try:
                results.append(future.result())
            except Exception as exc:
                failures.append(name)
                log(f"FAILED — {name}: {exc}")

    total = sum(item["downloaded_rows"] for item in results)
    log(f"\nCompleted boroughs: {len(results)}/5")
    log(f"Rows in completed boroughs: {total:,}")
    log(f"Elapsed this run: {(time.monotonic() - start) / 60:.1f} minutes")
    log(f"Files: {root.resolve()}")

    if failures:
        log("Run the same command again to resume failed boroughs.")
        raise SystemExit(1)

    if any(not item["count_matches"] for item in results):
        log("WARNING: source counts changed or records need reconciliation.")
        raise SystemExit(2)

    log("All five boroughs downloaded; counts match the initial checks.")


if __name__ == "__main__":
    main()