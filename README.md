# Which NYC Rental Buildings Need Another Inspection?

Interactive Information Visualization dashboard for NYC Housing Violation Histories.

The **final dashboard is static** (GitHub Pages–ready). Local preparation uses Python’s standard library and SQLite. There is no runtime API in the deployed site.

## Quick start (dashboard)

```bash
# If site/data already contains the exported files:
npm start
# → http://localhost:8000
```

Or: `python3 -m http.server 8000 --directory site`

## Reproduce from the raw download

```bash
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
python3 -m pipeline.export_site
python3 -m pipeline.export_site --notices   # ~300 MB notice shards for evidence panel

# 5. Serve
npm start
```

Python 3.10+. No pip packages required. Optional: `npm start` only launches the static server.

## What the dashboard does

1. **Neighborhood map** — open Class C backlog (default: last 5 years per 100 apartments), absolute/rate toggles  
2. **Building plot** — count vs rate, brush + select  
3. **Building context** — percentile vs current view + inspection timeline  
4. **Evidence** — original notices loaded on demand from gzip shards  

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

Publish the `site/` directory (for example as the `gh-pages` branch or `/docs`). Notice shards are optional for a first deploy; without them, map, scatter, KPIs, and timelines for top backlogs still work.

## Prototype server (legacy)

```bash
npm run prototype   # python3 scripts/server.py — Staten Island SQLite prototype
```
