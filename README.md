# Which NYC Rental Buildings Need Another Inspection?

Interactive Information Visualization dashboard for NYC Housing Violation Histories.

The **final dashboard is static** (GitHub Pages–ready). Local preparation uses Python and SQLite; the export and exploratory analysis modules also require Matplotlib. There is no runtime API in the deployed site.

## Quick start (dashboard)

```bash
# If site/data already contains the exported files:
npm start
# → http://localhost:8000
```

Or: `python3 -m http.server 8000 --directory site`

## Reproduce from the raw download

```bash
python3 -m pip install -r requirements.txt

# 1. Stage the citywide snapshot (stdlib + SQLite; ~3 minutes)
python3 -m pipeline.stage \
  --violations ../hpd_violations_download \
  --buildings ~/Downloads/Buildings_Subject_to_HPD_Jurisdiction_20261130.csv

# 2. Audit + benchmarks
python3 -m pipeline.audit
python3 -m pipeline.benchmarks

# 3. Exploratory findings (optional)
python3 -m pipeline.explore

# 4. Export browser datasets
python3 -m pipeline.export_site --notices   # ~300 MB notice shards for evidence panel

python3 -m pipeline.export_patterns
python3 scripts/check_release.py site

# 5. Serve
npm start
```

Python 3.10+. No pip packages required to serve the already exported files. Optional: `npm start` only launches the static server.

## What the dashboard does

1. **Neighborhood map** — open Class C backlog (default: last 5 years per 100 apartments), colors encode rates; tooltips also show counts  
2. **Building plot** — count vs rate, brush + select  
3. **Building context** — neighborhood, borough and city peer comparisons (20+ apartments) + inspection timeline  
4. **Evidence** — violation records loaded on demand; several can share one notice
5. **Follow-up shortlist** — save up to four buildings for comparison  

Eligible stock: active HPD buildings with 3+ apartments. Snapshot date: **2026-11-30**.

## Documentation

| Path | Contents |
|---|---|
| [`reports/audit/DECISIONS.md`](reports/audit/DECISIONS.md) | Locked methodology |
| [`reports/audit/AUDIT.md`](reports/audit/AUDIT.md) | Citywide data audit |
| [`reports/eda/FINDINGS.md`](reports/eda/FINDINGS.md) | Exploratory findings |
| [`reports/eda/SPEC.md`](reports/eda/SPEC.md) | Analytical specification |
| [`reports/eda/WIREFRAME.md`](reports/eda/WIREFRAME.md) | Layout / interaction |
| `dist/` + tag `prototype-submitted` | Graded prototype (preserved) |

## GitHub Pages

The Pages workflow publishes `site/` from main. Include the notice shards and pattern export for the full dashboard. Selecting a neighborhood uses its assigned buildings, even when a building-file borough differs from the polygon borough. Borough-only totals use building-file boroughs.

## Prototype server (legacy)

```bash
npm run prototype   # python3 scripts/server.py — Staten Island SQLite prototype
```
