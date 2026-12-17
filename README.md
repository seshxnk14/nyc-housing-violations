# Which NYC Rental Buildings Need Another Inspection?

Interactive Information Visualization dashboard for NYC Housing Violation Histories.

The **final dashboard is static** (GitHub Pages–ready). Local preparation uses Python and SQLite; the export and exploratory analysis modules also require Matplotlib. There is no runtime API in the deployed site.

## Dependencies

- **Serving the dashboard:** Python 3.10+ (stdlib `http.server` only; no pip packages required).
  - Optional: Node.js / `npm` for `package.json` script aliases (`npm start`).
- **Reproducing the data pipeline & EDA charts:**
  - Python 3.10+
  - `matplotlib>=3.6,<4` (see [`requirements.txt`](requirements.txt))
- **Frontend (loaded in browser):**
  - D3 v7 (`d3@7.9.0` via jsDelivr CDN in [`site/index.html`](site/index.html))

## How to run the project

### Quick start (pre-exported dashboard)

```bash
# If site/data already contains the exported files:
npm start
# → http://localhost:8000
```

Or without `npm`: `python3 -m http.server 8000 --directory site`

### Reproduce from the raw download

Download the raw datasets from NYC Open Data:
- **HPD Violations:** https://data.cityofnewyork.us/d/wvxf-dwi5
- **HPD Buildings:** https://data.cityofnewyork.us/d/kj4p-ruqc
- **2020 NTAs:** https://data.cityofnewyork.us/d/9nt8-h7nd

```bash
python3 -m pip install -r requirements.txt

# 1. Stage the citywide snapshot (stdlib + SQLite; ~3 minutes)
python3 -m pipeline.stage \
  --violations <path-to-hpd-violations-dir> \
  --buildings <path-to-hpd-buildings.csv>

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

## Example usage

1. **Compare boroughs:** Under **How do boroughs compare?**, the citywide 5-year open Class C rate is **12.35** per 100 apartments, while the **Bronx** is **25.63** (more than double). Click **Bronx** to filter the views below.
2. **Focus a neighborhood:** In **01 / Neighborhood backlog**, hover over Bronx NTAs to view rates and raw counts, then click a neighborhood to focus **02 / Buildings**.
3. **Explore outliers:** In **02 / Buildings**, switch between **Count versus rate** (log-log axes with the citywide rate reference line) and **Concentration vs. repetition · last 5 years** (colored by share on the busiest date). Use **Box select** + **Zoom to brush** to isolate high-rate buildings.
4. **Inspect a building:** Search for **`100292`** (Bronx) in **Find building**. **03 / Selected building** shows **40 apartments** and **378 open Class C violations** in the last 5 years (**945.0 per 100 apartments**), peer comparisons (20+ apartments), **Busiest contributing date**, and **Findings by inspection date**. **04 / Evidence** loads the underlying violation records on demand.
5. **Compare in the Follow-up shortlist:** Click **Add to follow-up shortlist** on **`100292`**, then search and add **`808705`** (Brooklyn). In **Follow-up shortlist**, both are compared on the standardized 5-year open Class C measure—showing how `808705` has nearly the same raw count (**381**) across **294 apartments** (**129.6 per 100**), whereas `100292` concentrates **378** records into **40 apartments** (**945.0 per 100**).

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
