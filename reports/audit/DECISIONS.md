# Checkpoint 1 — Locked decisions

Evidence: [`AUDIT.md`](AUDIT.md), [`audit.json`](audit.json), [`benchmarks.json`](benchmarks.json) (41/41 PASS). Snapshot **2026-11-30**.

These decisions are locked for the final dashboard unless later analysis shows they are wrong. They were chosen for accuracy over convenience.

---

## Locked

| Decision | Why |
|---|---|
| **Snapshot date = 2026-11-30** | Download start date in America/New_York. Ages never use the rebuild clock. |
| **History measures start on 2012-10-01** | HPD file is survivors-plus-new from that date. 23% of open records predate it. |
| **Age basis = inspection date** | Always present. Issue date is missing almost only for Class I; reissue dates are reissue events. |
| **Denominator = `legalclassa` only** | Apartments ≠ rooms. Never sum with `legalclassb`. |
| **Eligible stock = active buildings, life cycle Building, 3+ apartments** | Matches rental-building scope better than 1–2 unit homes (25% registered). Captures 86% of open Class C. |
| **Counts always shown beside rates** | Rankings barely overlap without a size floor. |
| **Default “highest rate” callouts require ≥20 apartments** | Below that, rates of 100–5,000 per 100 apartments are mostly small denominators. |
| **NYCHA stays in the eligible stock, marked** | Almost no open Class C in this snapshot; exclusion would be silent distortion. |
| **Geography = 2020 NTA names; community district as backup** | 99.6% of eligible apartments placeable; tracts are 2020. |
| **Class I never on an A–B–C severity scale** | Information orders, mostly registration. |
| **Primary map metric = open Class C inspected in the last 5 years, per 100 apartments** | Avoids pre-2012 backlog dominating geography. Toggle to absolute counts and to all open Class C. |
| **Windows are half-open** | Last 365 days = `(snapshot−365, snapshot]`. Fix the prototype’s inclusive BETWEEN. |
| **Recurrence-by-condition is out of the core four views** | Order numbers that repeat are too broad. Building-level “dates with B/C findings” and the inspection timeline stay. |
| **Condition categories = curated order-number groups only** | No keyword classifier presented as ground truth. |
| **Stack: local stdlib+SQLite → static GitHub Pages** | No DuckDB; no runtime Python API in production. |

---

## Dashboard analytical tasks (locked)

1. **Where** is recent hazardous backlog concentrated, after accounting for housing stock?
2. **How much** do absolute counts and per-apartment rates disagree about which buildings stand out?
3. **How unusual** is a selected building within an explicit comparison population?
4. **What evidence** (inspection history and original notices) supports looking at that building?

These four tasks map to four coordinated views. Everything else is secondary.
