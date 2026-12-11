# Wireframe — layout and interaction

One column on mobile; two zones on desktop. High contrast; body text ≥ 16px; chart labels ≥ 12px.

```
┌──────────────────────────────────────────────────────────────────────────┐
│ TITLE: Which NYC Rental Buildings Need Another Inspection?               │
│ Snapshot 2026-11-30 · Eligible: active, 3+ apartments · [Definitions ▾] │
│ Measure: [Open C · 5y rate ▾]   Geography: [All NYC ▾]   [Reset]         │
│ Chips: (none)                                                            │
├────────────────────────────────────────────┬─────────────────────────────┤
│                                            │  KPI                         │
│  VIEW 1 — Neighborhood map                 │  Buildings in view           │
│  (NYC only choropleth)                     │  Open C (5y)                 │
│                                            │  Rate / city rate            │
│                                            │                              │
│                                            │  VIEW 2 — Building plot      │
│                                            │  log count × log rate        │
│                                            │  brush + click               │
│                                            │  table: top by rate (≥20)    │
├────────────────────────────────────────────┴─────────────────────────────┤
│  VIEW 3 — Selected building                                              │
│  Address · ID · apartments · percentile vs city / vs selection           │
│  [distribution spark/histogram with marker]                              │
│  Inspection timeline (brushable)                                         │
├──────────────────────────────────────────────────────────────────────────┤
│  VIEW 4 — Evidence                                                       │
│  [Matching filters] [Full history]     notices lazy-loaded from shard    │
└──────────────────────────────────────────────────────────────────────────┘
```

## First-load story (for the recording)

1. City map on 5y open-C rate → Bronx / specific NTAs elevated vs housing stock.
2. Toggle to absolute counts → different neighborhood leaders.
3. Brush a high-rate neighborhood → building plot updates.
4. Select a building high on both count and rate → percentile context + timeline shows spread vs spike.
5. Open a timeline date → read original notices.
6. State limitations once, briefly.

## Interaction checklist (reviewer feedback)

- [ ] Comparative geography (not Staten Island only)
- [ ] Absolute vs normalized
- [ ] Building distribution / unusualness
- [ ] Linked selection + brush
- [ ] Details on demand (not pages of notices up front)
- [ ] Readable contrast and type
