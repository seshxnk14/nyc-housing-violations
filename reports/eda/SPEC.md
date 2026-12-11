# Analytical specification — final dashboard

Snapshot **2026-11-30**. Static GitHub Pages deployment. Local prep: Python stdlib + SQLite.

## Audience and decision

Someone deciding which rental buildings warrant a closer look at the administrative record—analyst, journalist, advocate, or course reviewer. The system shortlists using transparent measures; it does not score safety.

## Four coordinated views

### 1. Citywide neighborhood map (overview)

- **Mark:** choropleth of 2020 NTAs (NYC only; no pan to other states).
- **Default measure:** open Class C inspected in `(snapshot−5y, snapshot]`, per 100 eligible apartments.
- **Toggles:** absolute count; all open Class C (any inspection age); open B+C (5y) rate.
- **Denominator:** active buildings, 3+ apartments, assigned to the NTA (violation name or building tract). Unassigned and low-coverage areas use a distinct missing encoding, not zero.
- **Interaction:** click/brush neighborhood → filters the building plot and updates KPI strip. Filter ≠ destroy context: city reference rate stays visible.

### 2. Building comparison plot (zoom / filter)

- **Population:** eligible buildings in the current geographic selection (or citywide).
- **Default encoding:** x = open Class C (5y) count (log), y = rate per 100 apartments (log), optional size = apartments.
- **Alternative encoding (proposal-faithful):** x = distinct dates with B/C findings since 2012-10-01, y = open B/C (5y).
- **Interaction:** brush a region → linked highlight; click one building → selects it without clearing the brushed reference set. Search by address/ID.
- **Guardrail:** “Highest rate” table defaults to units ≥ 20; user can lower.

### 3. Building in context + inspection timeline (details)

- **Context:** histogram or density of the comparison population’s rate (or count), with the selected building marked; percentile text for city and current geography.
- **Timeline:** bars by inspection date since 2012-10-01 (or full range with pre-base visually distinguished); height = records that day; color/stack by class; click bar → filter notices to that date.
- **Summary metrics:** apartments, open C / B/C (5y and all), dates with B/C findings, reissued count, oldest open C inspection date. No composite risk score.

### 4. Evidence panel (details on demand)

- **One panel**, not two overlapping notice lists.
- Tabs or chips: matching selection / full building history.
- Lazy-load gzipped notice shard for that building (GitHub Pages). Show class, inspection date, status, order, apartment, description.
- Explicit caveat on every view: open = recorded open in the 2026-11-30 snapshot.

## Cross-view rules

- Selection styling is identical everywhere (one accent).
- Chips show active geography, measure, brush, and building; each is dismissible; Reset clears all.
- Filtering changes the population; highlighting does not. Selecting a building never removes the reference distribution needed to read it.
- Empty, missing, and zero are visually distinct.

## Data products the exporter must build

1. `meta.json` — snapshot, definitions, city reference rates.
2. `nta.json` + geometry — measures and denominators per NTA.
3. `buildings.json` (columnar / compressed) — one row per eligible building with precomputed measures.
4. `notices/{shard}.json.gz` — ~4k shards keyed by building ID.
5. Optional `cd.json` backup geography.

## Out of scope for Dec 17

- Condition-level recurrence as a primary view.
- Keyword condition classifiers.
- Live Open Data as the notice source (snapshot consistency).
- Public backend / DuckDB in the browser.
