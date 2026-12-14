"""Check the final dashboard and its two presentation cases, locally or on Pages."""
import argparse
import gzip
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

CASES = {96836: (215, 28, 152, "2026-09-23", 1),
         119033: (215, 85, 14, "2026-09-10", 1)}


def check(root):
    def read(path):
        try:
            if root.startswith(("https://", "http://")):
                with urlopen(root.rstrip("/") + "/" + path, timeout=45) as response:
                    return response.read()
            return (Path(root) / path).read_bytes()
        except OSError as exc:
            raise ValueError(f"{path}: {exc}") from exc

    def data(path):
        raw = read("data/" + path)
        return json.loads(gzip.decompress(raw) if path.endswith(".gz") else raw)

    def require(ok, message):
        if not ok:
            raise ValueError(message)

    require(b'follow-panel' in read("index.html") and b'initFollow' in read("app.js"),
            "Stage 9 shortlist missing from HTML or JavaScript")
    require(bool(read("styles.css").strip()), "Empty stylesheet")
    meta = data("meta.json")
    require(meta["snapshot_date"] == "2026-11-30", "Demo checks expect the verified November 2026 snapshot")
    require(len(data("boroughs.json")) == 5 and data("nta.geojson.gz")["features"], "Incomplete geography")
    buildings = data("buildings.json.gz")
    timelines = data("timelines_top.json.gz")
    patterns = data("patterns_5y.json.gz")
    require(patterns["snapshot"] == meta["snapshot_date"], "Pattern snapshot mismatch")
    for bid, expected in CASES.items():
        k = str(bid)
        index = next(i for i, val in enumerate(buildings["id"]) if str(val) == k)
        require(buildings["open_c_5y"][index] == expected[0], f"{bid}: building total mismatch")
        require(tuple(patterns["families"]["open_c_5y"][k]) == expected, f"{bid}: pattern mismatch")
        shard = bid % meta["guards"]["notice_shards"]
        notices = data(f"notices/{shard:04d}.json.gz")[k]
        days = Counter(n[2] for n in notices if n[1] == "C" and n[3] == 1 and
                       "2021-11-30" < (n[2] or "") <= meta["snapshot_date"])
        history = Counter()
        for day, cls, _, opened in timelines[k]:
            if cls == "C" and opened and "2021-11-30" < day <= meta["snapshot_date"]:
                history[day] += opened
        require(days == history, f"{bid}: notice and timeline date counts differ")
        peak = max(days.values(), default=0)
        tied = sorted(d for d, n in days.items() if n == peak)
        require((sum(days.values()), len(days), peak, next(iter(tied), None), len(tied)) == expected,
                f"{bid}: notices disagree with verified pattern")
        print(f"PASS {bid}: {sum(days.values())} matching violation records; {peak} on {tied[0]}")
    print("PASS: dashboard assets and both demonstration cases verified.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", nargs="?", default="site", help="site directory or deployed dashboard URL")
    try:
        check(p.parse_args().root)
    except (ValueError, OSError, KeyError, IndexError, StopIteration, EOFError) as exc:
        sys.exit(f"FAIL: {exc or 'expected data missing'}")
