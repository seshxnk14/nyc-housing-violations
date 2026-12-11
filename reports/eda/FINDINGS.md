# Exploratory findings

Snapshot **2026-11-30**. Eligible stock: active buildings with 3+ apartments (159,222 buildings, 2,714,243 apartments). Primary measure: currently open Class C records whose inspection date falls in the last 5 years. Open is administrative status in this snapshot, not proof of an unrepaired condition.

Charts are in `charts/`. Supporting tables are in `tables/`. These findings are candidates for the final presentation; each must still be shown live in the dashboard.

## Finding 1 — Normalization changes who stands out

Among buildings with ≥20 apartments, only **16 of the top 40** by open Class C count (last 5 years) also appear in the top 40 by per-apartment rate. **495** buildings sit in the top 5% on both measures (n=800 each). Those are the defensible shortlist seeds—not the raw count leaders alone.

Examples high on both include 765 LINCOLN AVENUE (Brooklyn), 2265 OLINVILLE AVENUE (Bronx), 8501 FT HAMILTON PARKWAY (Brooklyn).

Charts: `03_rank_change_count_to_rate.png`, `04_count_vs_rate_scatter.png`.

## Finding 2 — The Bronx holds disproportionate recent Class C backlog

The Bronx has **17.7%** of eligible apartments but **36.7%** of open Class C records inspected in the last 5 years (concentration ratio 2.07). Manhattan holds 34.6% of apartments and 18.5% of that backlog (ratio 0.53). Rates: Bronx **25.63** per 100 apartments vs Manhattan **6.6** and Brooklyn **13.59**.

This is a geographic pattern in administrative records, not a ranking of borough safety.

Charts: `01_borough_absolute_vs_rate.png`, `02_borough_concentration.png`.

## Finding 3 — Neighborhood rates vary widely; absolute and normalized leaders differ

Among 170 neighborhoods with ≥2,000 eligible apartments, the citywide rate is **12.4** open Class C (5y) per 100 apartments. Only **6** neighborhoods appear in both the top 15 by rate and the top 15 by count. Highest rates are led by Belmont, Fordham Heights, East Flatbush-Rugby. Largest absolute backlogs are led by Harlem (North), Flatbush, Concourse-Concourse Village.

Neighborhood assignment used violation NTA names where present, and building-file 2020 tracts otherwise (10,772 buildings filled from tracts).

Charts: `05_nta_top_rates.png`, `06_nta_top_counts.png`, `07_nta_rate_distribution.png`.

## Finding 4 — Much of the open Class C total is older than five years—and that share differs by borough

- **Manhattan**: 36.9% of open Class C in eligible buildings was inspected more than 5 years before the snapshot (36,325 of 98,413).
- **Bronx**: 23.8% of open Class C in eligible buildings was inspected more than 5 years before the snapshot (38,430 of 161,490).
- **Brooklyn**: 42.8% of open Class C in eligible buildings was inspected more than 5 years before the snapshot (80,843 of 188,799).
- **Queens**: 35.9% of open Class C in eligible buildings was inspected more than 5 years before the snapshot (21,832 of 60,738).
- **Staten Island**: 22.7% of open Class C in eligible buildings was inspected more than 5 years before the snapshot (958 of 4,226).

That is why the default map uses the five-year window. Including the full open total without a toggle would mix recent findings with long administrative backlog.

Chart: `08_open_c_age_by_borough.png`.

## Finding 5 — Buildings with similar open totals can have very different histories

Among the 500 largest open Class C (5y) backlogs in buildings with ≥20 apartments, **2.2%** have at least half of those records on a single inspection date, while **70.6%** spread B/C findings across 20+ dates with ≤15% on the peak date. Same headline count, different enforcement story—the original proposal’s point.

Chart: `09_concentrated_vs_repeated.png`.

## Worked context example (for the building-detail view)

**765 LINCOLN AVENUE** (Brooklyn, 294 apartments, NTA East New York-City Line): 381 open Class C (5y), **129.6** per 100 apartments — about the **98.1th** percentile among ≥20-apartment buildings citywide and the **98.5th** within its borough.

Chart: `10_building_in_context.png`.

## What these findings do not mean

- Open records are not confirmed present hazards.
- Rates are not the share of apartments affected.
- Neighborhood differences include inspection activity, reporting, and housing stock composition.
- The October 2026 heat-complaint policy change is visible as a hypothesis in the audit, not claimed as a causal finding here.
