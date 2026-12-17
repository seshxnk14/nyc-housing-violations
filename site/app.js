/** Static dashboard — all interaction runs in the browser. */

const $ = (s) => document.querySelector(s);
const fmt = (n) => Number(n || 0).toLocaleString();
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
  { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
));

const state = {
  meta: null,
  boroughs: [],
  nta: null,
  buildings: null,
  measure: "rate_c_5y",
  borough: "",
  ntaId: null,
  brushed: null, // Set of indices
  selected: null, // building index
  noticePage: 0,
  noticeCache: new Map(),
  timelines: null,
  color: null,
  // Data-space zoom window for the building scatter; null = show full extent.
  plotZoom: null,
  boxSelect: false,
};

async function loadGzipJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Could not load ${url} (${res.status})`);
  if (typeof DecompressionStream === "undefined") {
    throw new Error("This browser cannot decompress gzip files. Use a current Chrome, Firefox, or Safari.");
  }
  const stream = res.body.pipeThrough(new DecompressionStream("gzip"));
  const text = await new Response(stream).text();
  return JSON.parse(text);
}

/** Count field paired with the active measure (scatter always uses count × rate). */
function countKey(measure = state.measure) {
  if (measure === "open_c" || measure === "rate_c") return "open_c";
  if (measure === "rate_bc_5y") return "open_bc_5y";
  return "open_c_5y";
}

function countLabel(measure = state.measure) {
  return ({
    open_c_5y: "Open Class C count (5y)",
    rate_c_5y: "Open Class C count (5y)",
    open_c: "Open Class C count (any age)",
    rate_c: "Open Class C count (any age)",
    rate_bc_5y: "Open B+C count (5y)",
  })[measure];
}

function rateLabel(measure = state.measure) {
  return ({
    open_c_5y: "Open Class C / 100 apts (5y)",
    rate_c_5y: "Open Class C / 100 apts (5y)",
    open_c: "Open Class C / 100 apts (any age)",
    rate_c: "Open Class C / 100 apts (any age)",
    rate_bc_5y: "Open B+C / 100 apts (5y)",
  })[measure];
}

function measureLabel(measure = state.measure) {
  return ({
    rate_c_5y: "Open Class C / 100 apts (5y)",
    open_c_5y: "Open Class C count (5y)",
    rate_c: "Open Class C / 100 apts (any age)",
    open_c: "Open Class C count (any age)",
    rate_bc_5y: "Open B+C / 100 apts (5y)",
  })[measure];
}

function isRate(measure = state.measure) {
  return String(measure).startsWith("rate");
}

function buildingCount(bIndex, measure = state.measure) {
  return state.buildings[countKey(measure)][bIndex] || 0;
}

/** Rate per 100 apartments, or null when the denominator is unavailable. */
function buildingRate(bIndex, measure = state.measure) {
  const units = state.buildings.units[bIndex];
  if (!units) return null;
  return (100 * buildingCount(bIndex, measure)) / units;
}

/** Active measure value; null means unavailable (not a true zero). */
function measureValue(bIndex, measure = state.measure) {
  if (isRate(measure)) return buildingRate(bIndex, measure);
  return buildingCount(bIndex, measure);
}

function minPeerApartments() {
  return state.meta?.guards?.rate_ranking_min_apartments ?? 20;
}

function indicesInView() {
  const b = state.buildings;
  const out = [];
  for (let i = 0; i < b.id.length; i++) {
    // A selected polygon defines its own cohort, including cross-borough assignments.
    if (!state.ntaId && state.borough && String(b.boro[i]) !== state.borough) continue;
    if (state.ntaId && b.nta[i] !== state.ntaId) continue;
    out.push(i);
  }
  return out;
}

/** Eligible buildings in view with a positive count on the active measure family (log scatter). */
function indicesOnScatter(indices = indicesInView()) {
  return indices.filter((i) => buildingCount(i) > 0);
}

/** Eligible buildings in view with enough apartments for rate/peer callouts. */
function indicesPeerEligible(indices = indicesInView()) {
  const minU = minPeerApartments();
  return indices.filter((i) => state.buildings.units[i] >= minU);
}

function boroughIdFromName(name) {
  if (!name || !state.meta) return "";
  const want = String(name).toUpperCase().replace(/\s+/g, "");
  for (const [id, n] of Object.entries(state.meta.boroughs)) {
    if (String(n).toUpperCase().replace(/\s+/g, "") === want) return String(id);
  }
  return "";
}

function ntaFeature(id = state.ntaId) {
  if (!id || !state.nta) return null;
  return state.nta.features.find((x) => x.properties.id === id) || null;
}

/** Keep borough ↔ neighborhood ↔ building filters mutually consistent. */
function reconcileGeography({ fromNta = false, fromBuilding = false } = {}) {
  if (fromBuilding && state.selected != null) {
    const b = state.buildings;
    const i = state.selected;
    state.borough = String(b.boro[i]);
    state.ntaId = b.nta[i] || null;
    if ($("#borough")) $("#borough").value = state.borough;
    return;
  }
  if (state.ntaId) {
    const f = ntaFeature();
    if (!f) {
      state.ntaId = null;
      return;
    }
    const ntaBoro = boroughIdFromName(f.properties.boro);
    if (fromNta && ntaBoro) {
      state.borough = ntaBoro;
      if ($("#borough")) $("#borough").value = state.borough;
    } else if (state.borough && ntaBoro && state.borough !== ntaBoro) {
      // Conflicting chips would yield an empty intersection — drop the NTA.
      state.ntaId = null;
    }
  }
}

function setStatus(msg) { $("#status").textContent = msg; }
function setError(msg) {
  $("#error").hidden = !msg;
  $("#error").textContent = msg || "";
}

function renderChips() {
  const chips = [];
  if (state.measure !== "rate_c_5y") {
    chips.push(["measure", `Measure: ${measureLabel()}`]);
  }
  if (state.borough) {
    const name = state.meta.boroughs[state.borough];
    chips.push(["borough", `Borough: ${name}`]);
  }
  if (state.ntaId) {
    const f = ntaFeature();
    chips.push(["nta", `Neighborhood: ${f ? f.properties.name : state.ntaId}`]);
  }
  if (state.brushed) {
    chips.push(["brush", `Brushed: ${fmt(state.brushed.size)}`]);
  }
  if (state.selected != null) {
    chips.push(["building", state.buildings.address[state.selected]]);
  }
  $("#chips").innerHTML = chips.map(([key, label]) =>
    `<span class="chip">${esc(label)}<button type="button" data-dismiss="${key}" aria-label="Remove ${esc(label)}">×</button></span>`
  ).join("");
}

function cityReference(measure = state.measure) {
  const c = state.meta.city;
  if (measure === "rate_c_5y") return c.rate_c_5y;
  if (measure === "rate_c") return c.rate_c;
  if (measure === "rate_bc_5y") return c.rate_bc_5y;
  if (measure === "open_c_5y") return c.open_c_5y;
  if (measure === "open_c") return c.open_c;
  return null;
}

function formatMeasureValue(v, measure = state.measure) {
  if (v == null || !Number.isFinite(v)) return "Unavailable";
  if (isRate(measure)) return Number(v).toFixed(1);
  return fmt(Math.round(v));
}

/** Null = no eligible apartment stock (missing), distinct from a true zero count/rate. */
function ntaMetric(props, measure = state.measure) {
  if (!props.apartments) return null;
  const v = props[measure];
  return v == null || !Number.isFinite(v) ? null : v;
}

function ntaInSelectedBorough(props) {
  if (!state.borough) return true;
  return props.boro === state.meta.boroughs[state.borough];
}

function pairedRateKey(measure = state.measure) {
  if (measure === "open_c" || measure === "rate_c") return "rate_c";
  if (measure === "rate_bc_5y" || countKey(measure) === "open_bc_5y") return "rate_bc_5y";
  return "rate_c_5y";
}

function formatLegendTick(v, measure = state.measure) {
  if (isRate(measure)) return Number(v).toFixed(1);
  return fmt(Math.round(v));
}

function renderMapLegend(cap, color, measure) {
  const host = $("#map-legend");
  if (!host) return;
  const city = cityReference(measure);
  const unit = isRate(measure) ? "per 100 apts" : "records";
  const ticks = d3.range(0, 5).map((i) => (cap * i) / 4);
  const w = 320, h = 14, x0 = 8, y0 = 6;
  const x = d3.scaleLinear().domain([0, cap]).range([x0, x0 + w]);
  const stops = d3.range(0, 33).map((i) => {
    const t = i / 32;
    return { offset: `${t * 100}%`, color: color(t * cap) };
  });
  const cityInRange = city != null && city >= 0 && city <= cap;
  const cityMark = cityInRange
    ? `<line x1="${x(city)}" x2="${x(city)}" y1="${y0 - 2}" y2="${y0 + h + 2}" stroke="#14201f" stroke-width="1.5"/>
       <text x="${x(city)}" y="${y0 + h + 24}" text-anchor="middle" font-size="10" fill="#14201f">city ${formatLegendTick(city, measure)}</text>`
    : "";
  host.innerHTML = `
    <p class="map-legend-title">${esc(measureLabel(measure))}</p>
    <svg class="map-legend-bar" viewBox="0 0 340 58" role="img" aria-label="Color scale in ${esc(unit)}, 0 to citywide 95th percentile">
      <defs>
        <linearGradient id="map-ramp" x1="0%" x2="100%" y1="0%" y2="0%">
          ${stops.map((s) => `<stop offset="${s.offset}" stop-color="${s.color}"/>`).join("")}
        </linearGradient>
      </defs>
      <rect x="${x0}" y="${y0}" width="${w}" height="${h}" fill="url(#map-ramp)" stroke="#cfc9be"/>
      ${ticks.map((t, i) => {
        const anchor = i === 0 ? "start" : (i === ticks.length - 1 ? "end" : "middle");
        const label = i === ticks.length - 1
          ? `${formatLegendTick(t, measure)} (95th)`
          : formatLegendTick(t, measure);
        return `<line x1="${x(t)}" x2="${x(t)}" y1="${y0}" y2="${y0 + h}" stroke="#fff" stroke-width="1"/>
          <text x="${x(t)}" y="${y0 + h + 12}" text-anchor="${anchor}" font-size="10" fill="#3f4f4d">${label}</text>`;
      }).join("")}
      ${cityMark}
    </svg>
    <ul class="map-legend-swatches">
      <li><span class="swatch missing" aria-hidden="true"></span> No eligible apartments</li>
      ${state.nta.features.some(f => f.properties.apartments > 0 && ntaMetric(f.properties, measure) == null) ? '<li><span class="swatch unavailable"></span> Measure unavailable</li>' : ""}
      <li><span class="swatch excluded" aria-hidden="true"></span> Outside selected borough</li>
      <li><span class="swatch selected" aria-hidden="true"></span> Selected neighborhood</li>
    </ul>
    <p class="map-legend-note hint">Citywide 95th percentile caps the top color at ${formatLegendTick(cap, measure)}${city == null ? "" : ` · city ${formatLegendTick(city, measure)}`}. Values above the cap keep their exact figures in hover.</p>`;
}

function mapTooltipHtml(props) {
  const v = ntaMetric(props);
  const city = cityReference();
  const inBoro = ntaInSelectedBorough(props);
  const count = props[countKey()] || 0;
  let body;
  if (!props.apartments) {
    body = `<div><strong>No eligible apartments</strong> (not a zero ${isRate() ? "rate" : "count"})</div>`;
  } else if (v == null) {
    body = `<div><strong>Measure unavailable</strong></div>`;
  } else if (isRate()) {
    body = `<div><strong>${Number(v).toFixed(1)}</strong> per 100 apts</div>
      <div>${fmt(count)} matching records</div>
      <div>${fmt(props.apartments)} apartments</div>
      <div>City rate ${city == null ? "unavailable" : `${Number(city).toFixed(1)} per 100 apts`}</div>`;
  } else {
    const rateKey = pairedRateKey();
    const rate = props[rateKey];
    const rateCity = cityReference(rateKey);
    body = `<div><strong>${fmt(v)}</strong> matching records</div>
      <div>${fmt(props.apartments)} apartments</div>
      <div>${rate == null ? "Rate unavailable" : `${Number(rate).toFixed(1)} per 100 apts`}</div>
      <div>City rate ${rateCity == null ? "unavailable" : `${Number(rateCity).toFixed(1)} per 100 apts`}</div>`;
  }
  return `<strong>${esc(props.name)}</strong>
    <div>${esc(props.boro || "")}${inBoro ? "" : " · outside selected borough"}</div>
    ${body}`;
}

function renderMap() {
  const mapMeasure = pairedRateKey();
  const svg = d3.select("#map");
  svg.selectAll("*").remove();
  const width = 640, height = 640;
  const projection = d3.geoMercator().fitSize([width, height], state.nta);
  const path = d3.geoPath(projection);

  // Cap from all NTAs with eligible stock so borough filters do not rescale color.
  const values = state.nta.features
    .map((f) => ntaMetric(f.properties, mapMeasure))
    .filter((v) => v != null && Number.isFinite(v));
  const sorted = values.slice().sort(d3.ascending);
  const cap = d3.quantile(sorted, 0.95) || 1;
  const color = d3.scaleSequential(d3.interpolateYlOrRd).domain([0, cap]);
  state.color = color;

  const defs = svg.append("defs");
  defs.append("pattern")
    .attr("id", "hatch-excluded")
    .attr("patternUnits", "userSpaceOnUse")
    .attr("width", 6)
    .attr("height", 6)
    .append("path")
    .attr("d", "M0,6 l6,-6 M-1,1 l2,-2 M5,7 l2,-2")
    .attr("stroke", "#b7b1a6")
    .attr("stroke-width", 1.1);

  const tip = $("#map-tooltip");
  if (tip) {
    document.body.appendChild(tip);
    tip.hidden = true;
  }
  const g = svg.append("g").attr("class", "nta-layer");
  const paths = g.selectAll("path")
    .data(state.nta.features)
    .join("path")
    .attr("class", (d) => {
      const classes = ["nta"];
      const v = ntaMetric(d.properties, mapMeasure);
      if (!d.properties.apartments) classes.push("missing");
      else if (v == null) classes.push("unavailable");
      else if (v === 0) classes.push("zero");
      if (!ntaInSelectedBorough(d.properties)) classes.push("excluded");
      if (d.properties.id === state.ntaId) classes.push("selected");
      return classes.join(" ");
    })
    .attr("d", path)
    .attr("fill", (d) => {
      if (!ntaInSelectedBorough(d.properties)) return "url(#hatch-excluded)";
      const v = ntaMetric(d.properties, mapMeasure);
      if (!d.properties.apartments) return "var(--miss)";
      if (v == null) return "#e3e9ed";
      return color(Math.min(v, cap));
    })
    .on("click", (event, d) => {
      state.ntaId = state.ntaId === d.properties.id ? null : d.properties.id;
      state.brushed = null;
      state.plotZoom = null;
      reconcileGeography({ fromNta: true });
      refresh();
    })
    .on("mousemove", (event, d) => {
      if (!tip) return;
      tip.hidden = false;
      tip.innerHTML = mapTooltipHtml(d.properties);
      const pad = 12;
      const tw = tip.offsetWidth || 240;
      const th = tip.offsetHeight || 80;
      const left = event.clientX + pad + tw <= window.innerWidth - pad
        ? event.clientX + pad : event.clientX - tw - pad;
      const top = event.clientY + pad + th <= window.innerHeight - pad
        ? event.clientY + pad : event.clientY - th - pad;
      tip.style.left = Math.max(pad, left) + "px";
      tip.style.top = Math.max(pad, top) + "px";
    })
    .on("mouseleave", () => { if (tip) tip.hidden = true; });

  paths.filter((d) => d.properties.id === state.ntaId).raise();
  renderMapLegend(cap, color, mapMeasure);

  const note = $("#map-note");
  if (note) {
    note.textContent = "Map colors show records per 100 apartments; hover for counts. Click a neighborhood to focus the building plot.";
  }
}

function renderKpis(indices) {
  const b = state.buildings;
  let units = 0, countSum = 0;
  for (const i of indices) {
    units += b.units[i];
    countSum += buildingCount(i);
  }
  const rate = units ? (100 * countSum) / units : null;
  const plotted = indicesOnScatter(indices).length;
  const peers = indicesPeerEligible(indices).length;
  const primary = isRate() ? rate : countSum;
  const city = cityReference();
  const primaryLabel = isRate() ? "per 100 apts in view" : countLabel().replace(/ count.*/, "");
  const cityBit = city == null
    ? ""
    : (isRate() ? ` · city ${Number(city).toFixed(2)}` : ` · city ${fmt(city)}`);

  $("#kpis").innerHTML = `
    <div><strong>${fmt(indices.length)}</strong> eligible in view</div>
    <div><strong>${formatMeasureValue(primary)}</strong> ${esc(isRate() ? primaryLabel : "records (active measure)")}${cityBit}</div>
    <div><strong>${fmt(plotted)}</strong> on scatter · <strong>${fmt(peers)}</strong> peer-eligible (≥${minPeerApartments()} apts)</div>`;
}

function niceLogTicks(min, max, maxTicks = 7) {
  const out = [];
  for (let exp = -3; exp <= 5; exp++) {
    for (const m of [1, 2, 5]) {
      const v = m * 10 ** exp;
      if (v >= min * 0.999 && v <= max * 1.001) out.push(v);
    }
  }
  if (out.length <= maxTicks) return out;
  const step = Math.ceil(out.length / maxTicks);
  return out.filter((_, i) => i % step === 0);
}

function formatLogTick(t) {
  if (t < 1) return t.toFixed(t < 0.1 ? 2 : 1);
  if (t >= 1000) return `${Math.round(t / 1000)}k`;
  return fmt(Math.round(t));
}

function clampPlotZoom(zoom, fullX, fullY) {
  if (!zoom) return null;
  let { x0, x1, y0, y1 } = zoom;
  x0 = Math.max(fullX[0], Math.min(x0, fullX[1]));
  x1 = Math.max(fullX[0], Math.min(x1, fullX[1]));
  y0 = Math.max(fullY[0], Math.min(y0, fullY[1]));
  y1 = Math.max(fullY[0], Math.min(y1, fullY[1]));
  if (x1 / x0 < 1.15 || y1 / y0 < 1.15) return null;
  if (x0 <= fullX[0] * 1.001 && x1 >= fullX[1] * 0.999 &&
      y0 <= fullY[0] * 1.001 && y1 >= fullY[1] * 0.999) return null;
  return { x0, x1, y0, y1 };
}

function dragMode(shift = false) {
  return state.plotZoom && !state.boxSelect && !shift ? "pan" : "brush";
}

function updateZoomToolbar() {
  const zoomed = !!state.plotZoom;
  if (!zoomed) state.boxSelect = false;
  const box = $("#box-select");
  box.hidden = !zoomed;
  box.setAttribute("aria-pressed", String(state.boxSelect));
  box.title = state.boxSelect ? "Turn off to pan" : "Turn on to draw a selection rectangle";
  $("#plot").style.cursor = dragMode() === "pan" ? "grab" : "crosshair";
  const hint = $("#drag-hint");
  if (hint) hint.textContent = !zoomed ? "Drag across points to select buildings."
    : state.boxSelect ? "Drag to select. Turn off Box select to pan."
    : "Drag to pan. Use Box select or Shift-drag to select.";
  const brushed = !!(state.brushed && state.brushed.size);
  const reset = $("#zoom-reset");
  const brushBtn = $("#zoom-brush");
  if (reset) reset.disabled = !zoomed;
  if (brushBtn) brushBtn.disabled = !brushed;
}

function setPlotZoom(zoom) {
  state.plotZoom = zoom;
  updateZoomToolbar();
  refresh();
}

function zoomPlotBy(factor, focusPx = null) {
  const canvas = $("#plot");
  if (!canvas._scales) return;
  const { xScale, yScale, fullX, fullY, left, cssW, cssH, top, bottom, right } = canvas._scales;
  const [cx0, cx1] = xScale.domain();
  const [cy0, cy1] = yScale.domain();
  const fx = focusPx
    ? xScale.invert(Math.max(left, Math.min(cssW - right, focusPx.x)))
    : Math.sqrt(cx0 * cx1);
  const fy = focusPx
    ? yScale.invert(Math.max(top, Math.min(cssH - bottom, focusPx.y)))
    : Math.sqrt(cy0 * cy1);
  const nx0 = Math.exp(Math.log(fx) + (Math.log(cx0) - Math.log(fx)) * factor);
  const nx1 = Math.exp(Math.log(fx) + (Math.log(cx1) - Math.log(fx)) * factor);
  const ny0 = Math.exp(Math.log(fy) + (Math.log(cy0) - Math.log(fy)) * factor);
  const ny1 = Math.exp(Math.log(fy) + (Math.log(cy1) - Math.log(fy)) * factor);
  setPlotZoom(clampPlotZoom({ x0: nx0, x1: nx1, y0: ny0, y1: ny1 }, fullX, fullY));
}

function zoomPlotToBrush() {
  const canvas = $("#plot");
  if (!canvas._scales || !state.brushed || !state.brushed.size) return;
  const { pts, fullX, fullY } = canvas._scales;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const p of pts) {
    if (!state.brushed.has(p.i)) continue;
    x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x);
    y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
  }
  if (!Number.isFinite(x0)) return;
  if (x1 <= x0) { x0 /= 1.5; x1 *= 1.5; }
  if (y1 <= y0) { y0 /= 1.5; y1 *= 1.5; }
  // Pad in log space so points aren't glued to the frame.
  const padX = Math.max(1.2, Math.pow(x1 / x0, 0.08));
  const padY = Math.max(1.2, Math.pow(y1 / y0, 0.08));
  const next = { x0: x0 / padX, x1: x1 * padX, y0: y0 / padY, y1: y1 * padY };
  setPlotZoom(clampPlotZoom(next, fullX, fullY) || next);
}

// Sparse, keyed by building ID. Absence means zero only after reconciliation.
let patternData = null;
let patternsFailed = false;
const patternMode = () => $("#plot-mode").value === "pattern" && patternData && countKey() !== "open_c";
const patternRow = i => patternData?.[countKey()]?.[state.buildings.id[i]];
function peakPct(row) { return (100*row[2]/row[0]).toFixed(1)+"%"; }

async function loadPatterns() {
  try {
    const data = await loadGzipJson("data/patterns_5y.json.gz");
    if (data.version !== 1 || data.snapshot !== state.meta.snapshot_date) throw Error("Snapshot mismatch");
    for (const key of ["open_c_5y","open_bc_5y"]) {
      const family = data.families?.[key], b = state.buildings;
      if (!family || !b.id.every((id,i) => (family[id]?.[0] ?? 0) === b[key][i])) throw Error("Counts differ");
    }
    patternData = data.families;
  } catch { patternsFailed = true; }
  syncPatternMode();
  renderPeakCard();
  drawFollow();
}

function syncPatternMode() {
  const select = $("#plot-mode");
  const anyAge = countKey() === "open_c";
  select.options[1].disabled = !patternData || anyAge;
  if (select.options[1].disabled) select.value = "count";
  $("#pattern-availability").textContent = patternsFailed ? "Five-year concentration data unavailable for this snapshot." :
    anyAge ? "Choose a five-year measure to compare concentration." : !patternData ? "Loading five-year patterns…" : "";
  $("#pattern-key").hidden = !patternMode();
  $("#x-help").textContent = patternMode() ? "more distinct finding dates" : "more records";
  document.querySelectorAll(".pattern-only").forEach(el => el.hidden = !patternMode());
}

function renderPeakCard() {
  const i = state.selected;
  const row = i != null && patternRow(i);
  $("#peak-card").hidden = !row;
  if (!row) return;
  $("#peak-text").textContent = fmt(row[0])+" matching open records across "+fmt(row[1])+
    " distinct finding dates. "+fmt(row[2])+" ("+peakPct(row)+") on "+periodLabel(row[3])+
    (row[4]>1 ? "; earliest of "+fmt(row[4])+" dates tied for the peak." : ".");
}

function inspectPeak() {
  const row = patternRow(state.selected);
  if (!row || !historyRows.length) return;
  period = row[3];
  setEvidenceFilters("period");
  $("#ev-class").value = countKey()==="open_bc_5y" ? "BC" : "C";
  $("#ev-status").value = "1";
  renderHistory();
  drawNotices();
  $("#evidence-panel").scrollIntoView({behavior:"smooth",block:"start"});
}

function renderScatter(indices, livePan = false) {
  $("#plot-tooltip").hidden = true;
  const canvas = $("#plot");
  const wrap = $("#plot-wrap");
  const dpr = window.devicePixelRatio || 1;
  const cssW = wrap.clientWidth || 640;
  const cssH = Math.max(320, Math.round(cssW * 0.66));
  canvas.width = cssW * dpr;
  canvas.height = cssH * dpr;
  canvas.style.width = cssW + "px";
  canvas.style.height = cssH + "px";
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cssW, cssH);

  const family = patternMode() ? patternData[countKey()] : null;
  const pts = [];
  for (const i of indices) {
    const count = buildingCount(i);
    const rate = buildingRate(i);
    if (count <= 0 || rate == null || rate <= 0) continue;
    const pattern = family?.[state.buildings.id[i]];
    pts.push({ i, x: pattern ? pattern[1] : count, y: rate, share: pattern ? pattern[2]/pattern[0] : null });
  }

  const left = 52, right = 16, top = 16, bottom = 40;
  const plotTitle = $("#plot-title");
  if (plotTitle) plotTitle.textContent = patternMode() ? "Concentration vs. repetition" : "Count versus rate";
  const plotHint = $("#plot-hint");
  if (plotHint) {
    const zeroN = indices.length - pts.length;
    plotHint.innerHTML = (patternMode() ? "Each date contributed at least one matching record still open in the snapshot. " : "") + `<strong>${fmt(pts.length)}</strong> plotted · ${fmt(zeroN)} with zero records omitted. ` +
      '<span id="drag-hint"></span>'  +
      " Click a point to inspect it. Scroll to zoom.";
  }

  if (!pts.length) {
    ctx.fillStyle = "#3f4f4d";
    ctx.font = "14px var(--sans, system-ui, sans-serif)";
    ctx.textAlign = "center";
    ctx.fillText("No buildings with matching records in this view.", cssW / 2, cssH / 2);
    canvas._scales = null;
    updateZoomToolbar();
    if (!livePan) renderTopTable(indices);
    return;
  }

  const maxX = d3.max(pts, (p) => p.x) || 1;
  const maxY = d3.max(pts, (p) => p.y) || 1;
  const fullX = [0.5, maxX * 1.05];
  const fullY = [Math.min(0.05, d3.min(pts, p => p.y) / 1.1), maxY * 1.05];
  state.plotZoom = clampPlotZoom(state.plotZoom, fullX, fullY);
  const domainX = state.plotZoom ? [state.plotZoom.x0, state.plotZoom.x1] : fullX;
  const domainY = state.plotZoom ? [state.plotZoom.y0, state.plotZoom.y1] : fullY;
  const xScale = d3.scaleLog().domain(domainX).range([left, cssW - right]).clamp(true);
  const yScale = d3.scaleLog().domain(domainY).range([cssH - bottom, top]).clamp(true);

  ctx.strokeStyle = "#d5d0c6";
  ctx.fillStyle = "#3f4f4d";
  ctx.font = "11px var(--font-ui, system-ui, sans-serif)";
  ctx.textAlign = "center";
  for (const t of niceLogTicks(domainX[0], domainX[1])) {
    const x = xScale(t);
    ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, cssH - bottom); ctx.stroke();
    ctx.fillText(formatLogTick(t), x, cssH - 18);
  }
  ctx.textAlign = "right";
  for (const t of niceLogTicks(domainY[0], domainY[1], 6)) {
    const y = yScale(t);
    ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(cssW - right, y); ctx.stroke();
    ctx.fillText(formatLogTick(t), left - 6, y + 3);
  }
  ctx.textAlign = "center";
  ctx.fillText(patternMode() ? "Distinct dates contributing open records (5y) →" : `${countLabel()} →`, (left + cssW - right) / 2, cssH - 4);
  ctx.save();
  ctx.translate(14, (top + cssH - bottom) / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText("Per 100 apartments →", 0, 0);
  ctx.restore();

  // Clip points to the plot frame so zoomed-out neighbors don't bleed past axes.
  ctx.save();
  ctx.beginPath();
  ctx.rect(left, top, cssW - right - left, cssH - bottom - top);
  ctx.clip();

  const benchmark = cityReference(pairedRateKey());
  if (benchmark > 0 && benchmark >= domainY[0] && benchmark <= domainY[1]) {
    const y = yScale(benchmark);
    ctx.save();
    ctx.strokeStyle = "#633675";
    ctx.setLineDash([6,4]);
    ctx.beginPath(); ctx.moveTo(left,y); ctx.lineTo(cssW-right,y); ctx.stroke();
    ctx.restore();
  }
  const visible = [];
  const brushed = state.brushed;
  const r = pts.length > 40000 ? 1.6 : pts.length > 15000 ? 2.0 : 2.4;
  for (const p of pts) {
    if (p.x < domainX[0] || p.x > domainX[1] || p.y < domainY[0] || p.y > domainY[1]) continue;
    visible.push(p);
    const active = !brushed || brushed.has(p.i);
    ctx.fillStyle = active ? "rgba(15,92,87,0.38)" : "rgba(15,92,87,0.05)";
    if (p.share !== null && active) ctx.fillStyle = d3.interpolateBlues(0.32 + .68*p.share);
    if (state.selected === p.i) ctx.fillStyle = "#c2410c";
    ctx.beginPath();
    ctx.arc(xScale(p.x), yScale(p.y), state.selected === p.i ? 5 : r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  const selected = visible.find(p => p.i === state.selected);
  if (selected) {
    ctx.beginPath(); ctx.arc(xScale(selected.x),yScale(selected.y),6,0,Math.PI*2);
    ctx.fillStyle="#c2410c"; ctx.fill(); ctx.strokeStyle="#14201f"; ctx.stroke();
  }
  canvas._scales = { xScale, yScale, pts, visible, left, right, top, bottom, cssW, cssH, fullX, fullY };
  updateZoomToolbar();
  if (livePan) canvas.style.cursor = "grabbing";
  if (!livePan) renderTopTable(indices);
}

let listPage = 0;
let lastScope;
const pageSize = 25;

function renderTopTable(indices) {
  const b = state.buildings;
  const byRate = $("#building-order").value === "rate";
  const group = state.brushed ? [...state.brushed] : indicesOnScatter(indices);
  const summary = $("#brush-summary");
  summary.hidden = !state.brushed;
  $("#clear-brush").disabled = !state.brushed;
  if (state.brushed) {
    const units = group.reduce((sum,i) => sum + b.units[i], 0);
    const count = group.reduce((sum,i) => sum + buildingCount(i), 0);
    summary.textContent = !group.length ? "No buildings inside this brush. Drag again or clear the brush." : `${fmt(group.length)} selected · ${fmt(count)} records · ${fmt(units)} apartments · ${units ? (100*count/units).toFixed(2) : "—"} per 100 apartments`;
  }
  const rows = byRate ? indicesPeerEligible(group) : group;
  const value = byRate ? buildingRate : buildingCount;
  rows.sort((a,c) => value(c)-value(a) || b.id[a]-b.id[c]);
  const scope = [state.measure,state.borough,state.ntaId,byRate].join("/");
  if (scope !== lastScope) {
    listPage = 0;
    $("#plot-panel .table-wrap").scrollTop = 0;
  }
  lastScope = scope;
  listPage = Math.max(0, Math.min(listPage, Math.ceil(rows.length/pageSize)-1));
  const start = listPage * pageSize;
  $("#list-prev").disabled = !listPage;
  $("#list-next").disabled = start + pageSize >= rows.length;
  $("#table-hint").textContent = (rows.length ? `${fmt(start+1)}–${fmt(Math.min(start+pageSize,rows.length))} of ${fmt(rows.length)}` : "No matching buildings") +
    (state.brushed ? " in selection" : " in area") +
    (byRate ? ` · ${fmt(group.length-rows.length)} below the ${minPeerApartments()}-apartment cutoff. Choose count to see all.` : " · Highest counts first.");
  $("#top-rows").innerHTML = rows.slice(start,start+pageSize).map(i => `
    <tr data-i="${i}" class="${state.selected === i ? "active" : ""}">
      <td><button type="button">${esc(b.address[i])}</button><br><small>${esc(state.meta.boroughs[b.boro[i]])} · ID ${b.id[i]}</small></td>
      <td>${fmt(b.units[i])}</td><td>${fmt(buildingCount(i))}</td><td>${buildingRate(i).toFixed(1)}</td>${patternMode() ? `<td>${fmt(patternRow(i)[1])}</td><td>${peakPct(patternRow(i))}</td>` : ""}
    </tr>`).join("") || `<tr><td colspan="${patternMode()?6:4}">No buildings match this ranking.</td></tr>`;
}

function applyBrush(group) {
  state.brushed = group;
  listPage = 0;
  if (group) {
    $("#building-order").value = "count";
    if (state.selected != null && !group.has(state.selected)) {
      state.selected = null;
      loadDetail();
    }
  }
  refresh();
  $("#plot-panel .table-wrap").scrollTop = 0;
}

function selectBuilding(index, { alignGeography = false } = {}) {
  state.selected = index;
  state.noticePage = 0;
  if (alignGeography) {
    state.brushed = null;
    state.plotZoom = null;
    reconcileGeography({ fromBuilding: true });
  }
  refresh();
  loadDetail();
}

async function loadDetail() {
  const version = ++historyVersion;
  $("#evidence-controls").hidden = state.selected == null;
  $("#evidence-address").textContent = state.selected == null ? "" : state.buildings.address[state.selected]+" · ID "+state.buildings.id[state.selected];
  $("#ev-summary").textContent = "";
  $("#ev-retry").hidden = true;
  period = "";
  historyRows = [];
  $("#peak-action").disabled = true;
  $("#period-path").innerHTML = $("#history-key").innerHTML = "";
  for (const id of ["history-summary","history-help","date-detail"]) $("#"+id).textContent = "";
  setEvidenceFilters("measure");
  $("#timeline").textContent = "Loading inspection history…";
  if (state.selected == null) {
    $("#detail-body").hidden = true;
    $("#clear-building").hidden = true;
    $("#detail-title").textContent = "Select a building";
    $("#detail-meta").textContent = "Its place in the distribution, inspection history, and notices will appear here.";
    $("#notices").innerHTML = `<p class="empty">Select a building to load notices for this snapshot.</p>`;
    $("#notice-page").textContent = "";
    $("#notice-prev").disabled = $("#notice-next").disabled = true;
    return;
  }
  const b = state.buildings;
  const i = state.selected;
  const count = buildingCount(i);
  const rate = buildingRate(i);
  $("#clear-building").hidden = false;
  $("#detail-body").hidden = false;
  $("#detail-title").textContent = b.address[i];
  $("#detail-meta").textContent =
    `${state.meta.boroughs[b.boro[i]]} · Building ID ${b.id[i]} · ${fmt(b.units[i])} apartments` +
    (b.nycha[i] ? " · NYCHA" : "");
  $("#notices").textContent = "Loading notices…";
  $("#notice-page").textContent = "";
  $("#notice-prev").disabled = $("#notice-next").disabled = true;
  await drawTimeline(i, version);
  if (version === historyVersion) await drawNotices();
}

// Cache only the current building and measure. Brushing and zooming do not
// redefine the reference populations, which include eligible zero values.
let lastComparison = "";
function peerStats(values, selected) {
  if (!values.length) return null;
  values.sort((a,b) => a-b);
  const n = values.length;
  const lower = values.filter(v => v < selected).length;
  const equal = values.filter(v => v === selected).length;
  const median = (values[Math.floor((n-1)/2)] + values[Math.floor(n/2)]) / 2;
  return {n, lower, equal, higher:n-lower-equal, median, min:values[0], max:values[n-1]};
}

function peerNumber(v) {
  return v.toLocaleString("en-US", {maximumFractionDigits: isRate() ? 2 : 1});
}

function peerRow(name, values, selected) {
  const stats = peerStats(values, selected);
  const title = "<strong>" + esc(name) + "</strong>";
  if (!stats) return '<div class="peer-row">' + title + '<span>No eligible comparison buildings.</span></div>';
  const {n,lower,equal,higher,median,min,max} = stats;
  const groups = [["lower",lower],["equal",equal],["higher",higher]];
  const bars = groups.map(([label,k]) =>
    `<span class="peer-${label}" style="width:${100*k/n}%"></span>`).join("");
  const labels = groups.map(([label,k]) =>
    `<span><i class="peer-${label}" aria-hidden="true"></i>${fmt(k)} ${label}</span>`).join("");
  const flag = selected > max ? "Above peer range" : selected < min ? "Below peer range" : "";
  return `<div class="peer-row">
    <div>${title}<small>${fmt(n)} ${n===1?"building":"buildings"}${n<5?" · small group":""}</small></div>
    <div><div class="peer-track" aria-hidden="true">${bars}</div><div class="peer-counts">${labels}</div></div>
    <div>Median <strong>${peerNumber(median)}</strong><small>Range ${peerNumber(min)}–${peerNumber(max)}</small>
      ${flag ? `<small class="peer-alert">${flag}</small>` : ""}</div>
  </div>`;
}

function drawContext(index) {
  const key = index + ":" + state.measure;
  if (lastComparison === key) return;
  const b = state.buildings;
  const floor = minPeerApartments();
  const selected = measureValue(index);
  const included = b.units[index] >= floor;
  const nta = ntaFeature(b.nta[index]);
  const local = [], borough = [], city = [];
  if (!Number.isFinite(selected)) {
    $("#context").textContent = "Selected measure unavailable.";
    $("#peer-value").textContent = "";
    lastComparison = "";
    return;
  }
  for (let i=0; i<b.id.length; i++) {
    if (!(b.units[i] >= floor)) continue;
    const v = measureValue(i);
    if (!Number.isFinite(v)) continue;
    city.push(v);
    if (b.boro[i] === b.boro[index]) borough.push(v);
    if (nta && b.nta[i] === b.nta[index]) local.push(v);
  }
  $("#peer-value").textContent = measureLabel() + " · This building: " + peerNumber(selected) +
    " · Comparison: " + floor + "+ apartments. " +
    (included ? "Equal includes this building." : "This building is below the cutoff and excluded from the groups.");
  $("#context").innerHTML = (nta ? peerRow(nta.properties.name,local,selected)
    : '<p>Neighborhood unavailable for this building.</p>') +
    peerRow(state.meta.boroughs[b.boro[index]],borough,selected) +
    peerRow("All NYC",city,selected);
  $("#peer-method").textContent = "Each bar represents all buildings with at least " + floor +
    " apartments in that area, including those with zero matching records. The cutoff limits the effect of small denominators. Bar lengths show the share below, equal to or above this building’s value before rounding. The median is the middle building value. Zooming and brushing do not change these groups.";
  lastComparison = key;
}

async function ensureTimelines() {
  if (state.timelines) return;
  state.timelines = await loadGzipJson("data/timelines_top.json.gz");
}

let historyVersion = 0;
let historyRows = [];
let period = "";
const historyClasses = [
  ["C · Immediately hazardous","#963d16"], ["B · Hazardous","#dda34d"],
  ["A · Non-hazardous","#236d79"], ["I · Information order","#74648b"]
];
const historyStatus = [["Recorded open","#963d16"],["Recorded closed","#236d79"]];
const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const twoDigits = n => String(n).padStart(2,"0");
function periodLabel(key) {
  if (!key) return "All years";
  const [year,month,day] = key.split("-");
  return month ? [day,months[Number(month)-1],year].filter(Boolean).join(" ") : year;
}

function inHistory(day) {
  return !!day && day >= state.meta.coverage_base_date && day <= state.meta.snapshot_date;
}

// Both sources use inspection date, inclusive of the snapshot day.
async function drawTimeline(index, version) {
  const id = state.buildings.id[index];
  try { await ensureTimelines(); } catch { /* Fall back to the building's shard. */ }
  if (version !== historyVersion) return;
  let rows = state.timelines?.[id];
  if (!rows) {
    const notices = await ensureNotices(id);
    if (version !== historyVersion) return;
    if (!notices) {
      $("#timeline").textContent = "Inspection history unavailable for this building.";
      return;
    }
    rows = notices.map(n => [n[2],n[1],1,n[3]]);
  }
  historyRows = rows.filter(r => inHistory(r[0]));
  $("#peak-action").disabled = !historyRows.length;
  if (!historyRows.length) {
    $("#timeline").textContent = "No findings recorded within the history window.";
    return;
  }
  renderHistory();
}

function summarizeHistory(rows) {
  const classes = [0,0,0,0], dates = new Set();
  let total = 0, open = 0;
  for (const [day,cls,n,o] of rows) {
    dates.add(day);
    total += n;
    open += o;
    classes["CBAI".indexOf(cls)] += n;
  }
  return {total, dates:dates.size, classes, status:[open,total-open]};
}

// Include empty calendar intervals; never compress gaps between findings.
function calendarBins(rows, parent) {
  const start = state.meta.coverage_base_date, end = state.meta.snapshot_date;
  const [year,month] = parent.split("-").map(Number);
  const first = parent ? 1 : Number(start.slice(0,4));
  const last = month ? new Date(Date.UTC(year,month,0)).getUTCDate()
    : year ? 12 : Number(end.slice(0,4));
  const bins = [];
  for (let i=first;i<=last;i++) {
    const key = parent ? parent+"-"+twoDigits(i) : String(i);
    const covered = key >= start.slice(0,key.length) && key <= end.slice(0,key.length);
    const data = summarizeHistory(rows.filter(r => r[0].startsWith(key)));
    bins.push({key,covered,label:year && !month ? months[i-1] : i,...data});
  }
  return bins;
}

function choosePeriod(key) {
  period = key;
  state.noticePage = 0;
  setEvidenceFilters(key ? "period" : "all");
  renderHistory();
  drawNotices();
  $("#period-path [aria-current=true]")?.focus({preventScroll:true});
}

function renderHistory() {
  if (!historyRows.length) return;
  const byClass = $("#history-mode").value === "class";
  const legend = byClass ? historyClasses : historyStatus;
  const parts = item => byClass ? item.classes : item.status;
  const summary = summarizeHistory(historyRows.filter(r => r[0].startsWith(period)));
  const parent = period.slice(0,7);
  const bins = calendarBins(historyRows,parent);
  const path = ["",...[4,7,10].filter(n => n<=period.length).map(n=>period.slice(0,n))];
  const nav = $("#period-path");
  nav.innerHTML = path.map(k => `<button type="button" class="ghost" data-key="${k}" aria-current="${k===period}">${periodLabel(k)}</button>`).join("");
  nav.onclick = e => {
    const button = e.target.closest("button");
    if (button && button.dataset.key !== period) choosePeriod(button.dataset.key);
  };
  $("#history-summary").textContent = (period.length===10 ? "Selected day: " : "")+periodLabel(period)+" · "+fmt(summary.total)+(summary.total===1?" record":" records")+(period.length===10?"":" · "+fmt(summary.dates)+(summary.dates===1?" date with findings":" distinct dates with findings"));
  const peakRow = patternRow(state.selected);
  $("#history-key").innerHTML = legend.map(([name,color],i) =>
    `<span><i style="background:${color}"></i>${name} · <strong>${fmt(parts(summary)[i])}</strong></span>`).join("") +
    (peakRow ? `<span>★ Busiest contributing date</span>` : "");
  const interval = !parent ? "year" : parent.length===4 ? "month" : "day";
  $("#history-help").textContent = "Select a "+interval+(interval==="day" ? " to filter notices." : " to drill down and filter notices.")+
    " All classes · "+periodLabel(state.meta.coverage_base_date)+" – "+periodLabel(state.meta.snapshot_date)+". Gaps mean no recorded findings, not necessarily no inspections.";
  const host = $("#timeline");
  const width = Math.max(760,host.clientWidth || 0,bins.length*30+70);
  const step = (width-64)/bins.length;
  const peak = Math.max(1,...bins.map(b=>b.total));
  const y = d3.scaleLinear().domain([0,peak]).nice(5).range([218,28]);
  let svg = `<svg viewBox="0 0 ${width} 256" role="group" aria-label="Records by inspection ${interval}"><text x="8" y="15">Records</text>`;
  for (const tick of y.ticks(5).filter(Number.isInteger)) {
    svg += `<path d="M48 ${y(tick)}H${width-12}" stroke="#ccd6d4"/><text x="42" y="${y(tick)+4}" text-anchor="end">${fmt(tick)}</text>`;
  }
  const describe = b => [periodLabel(b.key),fmt(b.total)+" records",b.dates+" finding dates",
    ...legend.map(([label],i)=>label+": "+fmt(parts(b)[i]))].join(" · ");
  bins.forEach((b,i)=>{
    const x = 48+i*step;
    if (!b.covered) {
      svg += `<rect x="${x}" y="28" width="${step}" height="190" fill="#dce1df"><title>Outside coverage</title></rect>`;
    }
    if (peakRow && peakRow[3].startsWith(b.key) && b.total) {
      svg += `<text x="${x+step/2}" y="16" text-anchor="middle">★<title>Busiest contributing date · ${peakRow[3]}</title></text>`;
    }
    if (b.total) {
      svg += `<g role="button" tabindex="0" data-period="${b.key}" aria-label="${esc(describe(b))}" aria-pressed="${period===b.key}">`;
      let base = 0;
      parts(b).forEach((n,j)=>{
        if (n) svg += `<rect x="${x+.13*step}" width="${.74*step}" y="${y(base+n)}" height="${y(base)-y(base+n)}" fill="${legend[j][1]}"/>`;
        base += n;
      });
      svg += `<rect class="target" x="${x+1}" y="22" width="${step-2}" height="198" fill="transparent"/></g>`;
    }
    svg += `<text x="${x+step/2}" y="239" text-anchor="middle">${b.label}</text>`;
  });
  host.innerHTML = svg+"</svg>";
  if (period.length !== 10) host.scrollLeft = 0;
  const detail = $("#date-detail");
  detail.textContent = "";
  const lookup = e => e.target.closest("[data-period]")?.dataset.period;
  host.onmouseover = host.onfocusin = e => {
    const bin = bins.find(b=>b.key===lookup(e));
    detail.textContent = bin ? describe(bin) : "";
  };
  host.onmouseleave = host.onfocusout = () => { detail.textContent = ""; };
  host.onclick = e => { if (lookup(e)) choosePeriod(lookup(e)); };
  host.onkeydown = e => {
    if (lookup(e) && ["Enter"," "].includes(e.key)) { e.preventDefault(); choosePeriod(lookup(e)); }
  };
}

async function ensureNotices(buildingId) {
  const shard = buildingId % state.meta.guards.notice_shards;
  const key = String(shard);
  if (!state.noticeCache.has(key)) {
    try {
      const payload = await loadGzipJson(`data/notices/${String(shard).padStart(4, "0")}.json.gz`);
      state.noticeCache.set(key, payload);
    } catch {
      return null;
    }
  }
  const payload = state.noticeCache.get(key);
  if (!payload) return null;
  return payload[String(buildingId)] || [];
}

let evidenceRequest = 0;
let evidenceMeasure = "";
function measureFilters() {
  return {cls:countKey()==="open_bc_5y" ? "BC" : "C", status:"1",
    window:countKey()==="open_c" ? "all" : "five"};
}
function setEvidenceFilters(mode) {
  evidenceMeasure = state.measure;
  const f = mode === "measure" ? measureFilters() :
    {cls:"", status:"", window:mode === "period" ? "period" : "all"};
  $("#ev-period").hidden = !period;
  $("#ev-period").textContent = period ? periodLabel(period) : "Timeline selection";
  $("#ev-class").value = f.cls;
  $("#ev-status").value = f.status;
  $("#ev-window").value = f.window;
  state.noticePage = 0;
}
function evidencePreset(mode) {
  if (period) {
    period = "";
    renderHistory();
  }
  setEvidenceFilters(mode);
  drawNotices();
}

// Inspection date, not issuance or current status date. Keep older records
// eligible for any-age totals even before the timeline coverage start.
function filterEvidence(notices, f, selectedPeriod, snapshot) {
  const cutoff = String(Number(snapshot.slice(0,4))-5) + snapshot.slice(4);
  return notices.filter(n => {
    if (f.cls && !(f.cls==="BC" ? n[1]==="B" || n[1]==="C" : n[1]===f.cls)) return false;
    if (f.status!=="" && String(n[3])!==f.status) return false;
    if (f.window==="period") return inHistory(n[2]) && n[2].startsWith(selectedPeriod);
    if (f.window==="five") return n[2]>cutoff && n[2]<=snapshot;
    return true;
  });
}

async function drawNotices() {
  if (state.selected == null) return;
  const request = ++evidenceRequest, version = historyVersion;
  const index = state.selected;
  const id = state.buildings.id[index];
  const f = {cls:$("#ev-class").value,status:$("#ev-status").value,window:$("#ev-window").value};
  const target = measureFilters();
  const matches = f.cls===target.cls && f.status===target.status && f.window===target.window;
  const all = !f.cls && !f.status && f.window==="all";
  $("#ev-match").setAttribute("aria-pressed",String(matches));
  $("#ev-all").setAttribute("aria-pressed",String(all));
  const summary = $("#ev-summary");
  summary.classList.remove("warning");
  summary.textContent = "Loading records…";
  $("#ev-retry").hidden = true;
  $("#notice-page").textContent = "";
  $("#notice-prev").disabled = $("#notice-next").disabled = true;
  $("#notices").scrollTop = 0;
  $("#notices").innerHTML = "";
  const notices = await ensureNotices(id);
  if (version !== historyVersion || request !== evidenceRequest) return;
  if (!notices) {
    summary.textContent = "Records could not be loaded. The matching count is unknown.";
    summary.classList.add("warning");
    $("#ev-retry").hidden = false;
    return;
  }
  const snapshot = state.meta.snapshot_date;
  let rows = filterEvidence(notices,f,period,snapshot);
  const label = f.window==="period" ? periodLabel(period) : f.window==="five"
    ? "Five years through "+periodLabel(snapshot) : "Any age";
  const peakRow = patternMode() && patternRow(index);
  const matchesPeak = peakRow && f.window==="period" && period===peakRow[3] && f.cls===target.cls && f.status===target.status;
  const expected = matches ? buildingCount(index) : matchesPeak ? peakRow[2] :
    f.window==="period" && !f.status && !f.cls ?
      summarizeHistory(historyRows.filter(r=>r[0].startsWith(period))).total : null;
  const mismatch = expected != null && expected !== rows.length;
  summary.classList.toggle("warning",mismatch);
  const recordLabel = fmt(rows.length) + (rows.length === 1 ? " record" : " records");
  summary.textContent = recordLabel+" · "+label+
    (mismatch ? " · Expected "+fmt(expected)+" from the dashboard. Check data coverage." :
      matches ? " · Matches the selected building measure" : matchesPeak ? " · Matches the busiest-date count" :
      f.window==="period" ? " · Linked to inspection history" : all ? " · Full building record" : " · Custom filters");
  rows = [...rows].sort((a, c) => String(c[2]).localeCompare(String(a[2])) || c[0] - a[0]);
  const pageSize = 30;
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  state.noticePage = Math.max(0, Math.min(state.noticePage, pages - 1));
  const slice = rows.slice(state.noticePage * pageSize, state.noticePage * pageSize + pageSize);
  $("#notices").innerHTML = slice.map((n) => `
    <article class="notice">
      <div class="notice-head">
        <strong>Inspected ${esc(n[2] || "Date unavailable")}</strong>
        <span class="tag">Class ${esc(n[1])}</span>
        <span class="tag ${n[3] ? "open" : ""}">${n[3] ? "Recorded open" : "Recorded closed"}</span>
        <span>Violation ${esc(n[0])}</span>
      </div>
      <span class="tag">${esc(n[6] || "Notice type unavailable")}</span>
      <p>${esc(n[11])}</p>
      <div class="sub">${esc(n[4])} · Status date ${esc(n[5] || "Unavailable")}<br>
      Apartment: ${esc(n[8] || "Not specified")} · Order ${esc(n[7] || "—")} · Issued ${esc(n[10] || "Unavailable")}</div>
    </article>`).join("") || `<p class="empty">No records match these filters.</p>`;
  $("#notice-page").textContent = recordLabel + (rows.length ? ` · Page ${state.noticePage + 1} / ${pages}` : "");
  $("#notice-prev").disabled = state.noticePage === 0;
  $("#notice-next").disabled = state.noticePage >= pages - 1;
}


/** Full-city borough comparison; geography filters never change this reference pool. */
function renderBoroughComparison() {
  const host = $("#borough-comparison");
  if (!host) return;
  const key = countKey();
  const rows = state.boroughs.map(b => ({
    ...b, count: b[key],
    rate: b.apartments > 0 && Number.isFinite(b[key]) ? 100 * b[key] / b.apartments : null
  }));
  const totalUnits = rows.reduce((s,b) => s + b.apartments, 0);
  const totalCount = rows.reduce((s,b) => s + b.count, 0);
  const city = totalUnits > 0 ? 100 * totalCount / totalUnits : null;
  const maximum = Math.max(1, city || 0, ...rows.map(b => b.rate || 0)) * 1.08;
  rows.sort((a,b) => (b.rate ?? -1) - (a.rate ?? -1));
  $("#borough-measure").textContent = rateLabel();
  $("#borough-reference").textContent = city == null ? "City rate unavailable" : `City: ${city.toFixed(2)} per 100 apartments · dashed line`;
  host.innerHTML = rows.map(b => {
    const active = String(b.boro) === state.borough;
    const countShare = totalCount > 0 ? (100*b.count/totalCount).toFixed(1) + "%" : "—";
    const unitShare = totalUnits > 0 ? (100*b.apartments/totalUnits).toFixed(1) + "%" : "—";
    return `<button type="button" class="borough-row${active ? " active" : ""}" data-borough="${b.boro}" aria-pressed="${active}">
      <span class="borough-name">${esc(b.name)}${active ? ' <span class="borough-selected">Selected</span>' : ""}</span>
      <span class="borough-track" aria-hidden="true"><span class="borough-fill" style="width:${100*(b.rate || 0)/maximum}%"></span>${city == null ? "" : `<span class="borough-city-line" style="left:${100*city/maximum}%"></span>`}</span>
      <strong class="borough-rate">${b.rate == null ? "—" : b.rate.toFixed(2)}<span class="sr-only"> per 100 apartments</span></strong>
      <span class="borough-evidence">${fmt(b.count)} records · ${fmt(b.apartments)} apartments</span>
      <span class="borough-shares">${countShare} of records · ${unitShare} of apartments</span>
    </button>`;
  }).join("");
  host.onclick = e => {
    const row = e.target.closest("[data-borough]");
    if (!row) return;
    state.borough = state.borough === row.dataset.borough ? "" : row.dataset.borough;
    state.ntaId = null;
    state.brushed = null;
    state.plotZoom = null;
    $("#borough").value = state.borough;
    refresh();
    host.querySelector(`[data-borough="${row.dataset.borough}"]`)?.focus({preventScroll:true});
  };
}

function refresh() {
  syncPatternMode();
  reconcileGeography();
  const indices = indicesInView();
  if (state.selected != null && !indices.includes(state.selected)) {
  state.selected = null;
  loadDetail();
  }
  // Drop brush members that left the geographic view.
  if (state.brushed) {
    const keep = new Set(indices.filter((i) => state.brushed.has(i)));
    if (keep.size !== state.brushed.size) state.brushed = keep.size ? keep : null;
  }
  renderChips();
  renderPeakCard();
  drawFollow();
  renderMap();
  renderKpis(indices);
  renderBoroughComparison();
  renderScatter(indices);
  const plotted = indicesOnScatter(indices).length;
  const peers = indicesPeerEligible(indices).length;
  const scope = [
    state.borough ? state.meta.boroughs[state.borough] : "All NYC",
    state.ntaId ? (ntaFeature()?.properties?.name || "neighborhood") : null,
  ].filter(Boolean).join(" · ");
  setStatus(
    `${scope} · ${fmt(indices.length)} eligible · ${fmt(plotted)} on scatter · ` +
    `${fmt(peers)} peer-eligible (≥${minPeerApartments()} apts) · ${measureLabel()}`
  );

  if (state.selected != null) {
    if (evidenceMeasure !== state.measure) evidencePreset("measure");
    // Reference groups follow the selected address, independent of plot filters.
    drawContext(state.selected);
    const b = state.buildings;
    const i = state.selected;
    const count = buildingCount(i);
    const rate = buildingRate(i);
    $("#detail-metrics").innerHTML = `
      <div><strong>${fmt(count)}</strong><span>${esc(countLabel())}</span></div>
      <div><strong>${rate == null ? "—" : rate.toFixed(1)}</strong><span>${esc(rateLabel())}</span></div>
      ${countKey() === "open_c" ? "" : `<div><strong>${fmt(b.open_c[i])}</strong><span>Open Class C (any age)</span></div>`}
      <div><strong>${fmt(b.dates_bc_since_base[i])}</strong><span>B/C finding dates since Oct 2012</span></div>`;
  }
}

function resetAll() {
  $("#plot-mode").value = "count";
  listPage = 0;
  $("#building-order").value = "rate";
  state.borough = "";
  state.ntaId = null;
  state.brushed = null;
  state.selected = null;
  state.plotZoom = null;
  state.measure = "rate_c_5y";
  $("#measure").value = state.measure;
  $("#borough").value = "";
  $("#search").value = "";
  setError("");
  refresh();
  loadDetail();
}

function bindPlotInteraction() {
  const canvas = $("#plot");
  const brushEl = $("#brush-rect");
  let drag = null;
  $("#box-select").onclick = () => {
    if (!state.plotZoom || drag) return;
    state.boxSelect = !state.boxSelect;
    updateZoomToolbar();
  };

  function localXY(e) {
    const rect = canvas.getBoundingClientRect();
    return { x: e.clientX - rect.left, y: e.clientY - rect.top, rect };
  }

  function showBrush(d) {
    if (!brushEl) return;
    const x = Math.min(d.x0, d.x1), y = Math.min(d.y0, d.y1);
    const w = Math.abs(d.x1 - d.x0), h = Math.abs(d.y1 - d.y0);
    brushEl.hidden = false;
    brushEl.style.left = `${x}px`;
    brushEl.style.top = `${y}px`;
    brushEl.style.width = `${w}px`;
    brushEl.style.height = `${h}px`;
  }

  function hideBrush() {
    if (brushEl) brushEl.hidden = true;
  }

  canvas.addEventListener("wheel", (e) => {
    if (!canvas._scales) return;
    e.preventDefault();
    const { x, y } = localXY(e);
    // deltaY > 0 → zoom out
    const factor = e.deltaY > 0 ? 1.25 : 0.8;
    zoomPlotBy(factor, { x, y });
  }, { passive: false });

  canvas.addEventListener("mousedown", (e) => {
    if (!canvas._scales) return;
    const { x, y } = localXY(e);
    const mode = dragMode(e.shiftKey);
    drag = {
      mode,
      x0: x, y0: y, x1: x, y1: y,
      startZoom: state.plotZoom ? { ...state.plotZoom } : null,
      moved: false,
    };
    if (mode === "pan") canvas.style.cursor = "grabbing";
  });

  window.addEventListener("mousemove", (e) => {
    if (!drag || !canvas._scales) return;
    const { x, y } = localXY(e);
    drag.x1 = x; drag.y1 = y;
    if (Math.abs(x - drag.x0) > 3 || Math.abs(y - drag.y0) > 3) drag.moved = true;

    if (drag.mode === "brush") {
      showBrush(drag);
      return;
    }

    if (drag.mode === "pan" && drag.startZoom) {
      const { xScale, yScale, fullX, fullY } = canvas._scales;
      const dxPx = drag.x1 - drag.x0;
      const dyPx = drag.y1 - drag.y0;
      // Translate in log-data space by the inverse of the pixel delta.
      const xAt0 = xScale.invert(drag.x0);
      const xAt1 = xScale.invert(drag.x0 + dxPx);
      const yAt0 = yScale.invert(drag.y0);
      const yAt1 = yScale.invert(drag.y0 + dyPx);
      const ratioX = xAt0 / xAt1;
      const ratioY = yAt0 / yAt1;
      state.plotZoom = clampPlotZoom({
        x0: drag.startZoom.x0 * ratioX,
        x1: drag.startZoom.x1 * ratioX,
        y0: drag.startZoom.y0 * ratioY,
        y1: drag.startZoom.y1 * ratioY,
      }, fullX, fullY) || drag.startZoom;
      // Live pan without full refresh of map/KPIs — redraw scatter only.
      renderScatter(indicesInView(), true);
    }
  });

  window.addEventListener("mouseup", (e) => {
    if (!drag || !canvas._scales) { drag = null; hideBrush(); return; }
    const { xScale, yScale, visible: pts, fullX, fullY } = canvas._scales;
    const { x, y } = localXY(e);
    drag.x1 = x; drag.y1 = y;
    hideBrush();

    if (!drag.moved) {
      // Click: nearest point in view.
      let best = null, bestD = 64;
      for (const p of pts) {
        const dx = xScale(p.x) - drag.x0, dy = yScale(p.y) - drag.y0;
        const d = dx * dx + dy * dy;
        if (d < bestD) { bestD = d; best = p; }
      }
      if (best) {
        const same = pts.filter(p => p.x === best.x && p.y === best.y);
        if (same.length > 1) applyBrush(new Set(same.map(p => p.i)));
        else {
          if (state.brushed && !state.brushed.has(best.i)) state.brushed = null;
          selectBuilding(best.i);
        }
      }
      drag = null;
      updateZoomToolbar();
      return;
    }

    if (drag.mode === "brush") {
      const xMin = Math.min(drag.x0, drag.x1), xMax = Math.max(drag.x0, drag.x1);
      const yMin = Math.min(drag.y0, drag.y1), yMax = Math.max(drag.y0, drag.y1);
      const brushed = new Set();
      for (const p of pts) {
        const px = xScale(p.x), py = yScale(p.y);
        if (px >= xMin && px <= xMax && py >= yMin && py <= yMax) brushed.add(p.i);
      }
      drag = null;
      applyBrush(brushed);
      return;
    }

    // Pan end — already applied live; clamp once more.
    if (drag.mode === "pan" && state.plotZoom) {
      state.plotZoom = clampPlotZoom(state.plotZoom, fullX, fullY);
      updateZoomToolbar();
      refresh();
    }
    drag = null;
    updateZoomToolbar();
  });

  canvas.addEventListener("mousemove", (e) => {
    if (drag || !canvas._scales) return;
    const tip = $("#plot-tooltip");
    const { x: mx, y: my, rect } = localXY(e);
    const { xScale, yScale, visible: pts } = canvas._scales;
    let best = null, bestD = 36;
    for (const p of pts) {
      const dx = xScale(p.x) - mx, dy = yScale(p.y) - my;
      const d = dx * dx + dy * dy;
      if (d < bestD) { bestD = d; best = p; }
    }
    if (!best) { tip.hidden = true; return; }
    const b = state.buildings;
    const count = buildingCount(best.i);
    const rate = buildingRate(best.i);
    tip.hidden = false;
    tip.innerHTML = `<strong>${esc(b.address[best.i])}</strong><br>${fmt(count)} records · ${rate == null ? "rate unavailable" : `${rate.toFixed(1)} / 100 apts`}`;
    const pr = patternMode() ? patternRow(best.i) : null;
    if (pr) tip.innerHTML += `<br>${fmt(b.units[best.i])} apartments · ${pr[1]} finding dates<br>${peakPct(pr)} on busiest date`;
    const overlaps = pts.filter(p => p.x === best.x && p.y === best.y).length;
    if (overlaps > 1) tip.innerHTML = `<strong>${fmt(overlaps)} buildings at this point</strong><br>${pr ? pr[1]+" finding dates" : fmt(count)+" records"} · ${rate.toFixed(1)} per 100<br>Click to compare them below`;
    tip.style.left = Math.min(mx + 12, rect.width - 220) + "px";
    tip.style.top = Math.max(0, my - 48) + "px";
  });
  canvas.addEventListener("mouseleave", () => { $("#plot-tooltip").hidden = true; });
}

// The shortlist stores only building IDs, scoped to this snapshot.
let follow = [], followKey, indexById;
function initFollow() {
  indexById = new Map(state.buildings.id.map((id,i)=>[String(id),i]));
  followKey = "hpd-shortlist:"+state.meta.snapshot_date;
  try {
    const saved = JSON.parse(localStorage.getItem(followKey) || "[]");
    if (Array.isArray(saved)) follow = [...new Set(saved)].filter(id=>indexById.has(id)).slice(0,4);
  } catch { /* A blocked store still allows comparison during this session. */ }
  $("#save-follow").onclick = () => {
    if (state.selected == null || follow.length >= 4) return;
    const id = String(state.buildings.id[state.selected]);
    if (!follow.includes(id)) { follow.push(id); persistFollow(); }
  };
  $("#follow-list").onclick = e => {
    const btn = e.target.closest("button[data-id]");
    if (!btn || !follow.includes(btn.dataset.id)) return;
    if (btn.dataset.action === "remove") {
      follow = follow.filter(id=>id!==btn.dataset.id); persistFollow(); return;
    }
    state.measure = $("#measure").value = "rate_c_5y";
    $("#building-order").value = "rate";
    $("#plot-mode").value = patternData ? "pattern" : "count";
    selectBuilding(indexById.get(btn.dataset.id),{alignGeography:true});
    $("#detail-title").scrollIntoView({block:"start"});
  };
}
function persistFollow() {
  try { localStorage.setItem(followKey,JSON.stringify(follow)); }
  catch { $("#follow-status").textContent = "Your browser can keep this list only until you reload."; }
  drawFollow();
}
function drawFollow() {
  if (!indexById) return;
  const b = state.buildings, saved = follow.includes(String(b.id[state.selected]));
  const btn = $("#save-follow");
  btn.disabled = saved || follow.length===4;
  btn.textContent = saved ? "Already shortlisted" : follow.length===4 ? "Shortlist full (4)" : "Add to follow-up shortlist";
  $("#follow-list").innerHTML = !follow.length ? "<p>No saved buildings. Select a building and add it from View 3.</p>" :
    '<div style="overflow-x:auto"><table><thead><tr><th>Building</th><th>Apartments</th><th>Open C (5y)</th><th>Per 100</th><th>Finding dates</th><th>Busiest date</th><th>Share on that date</th><th>Actions</th></tr></thead><tbody>'+
    follow.map(id=>{
      const i=indexById.get(id), row=patternData?.open_c_5y?.[id], n=b.open_c_5y[i];
      return `<tr><th scope="row">${esc(b.address[i])}<br><small>ID ${esc(id)}</small></th><td>${fmt(b.units[i])}</td><td>${fmt(n)}</td><td>${buildingRate(i,"rate_c_5y")?.toFixed(1) ?? "—"}</td><td>${row?fmt(row[1]):n?"Unavailable":"0"}</td><td>${row?periodLabel(row[3])+(row[4]>1?" (earliest tie)":""):"—"}</td><td>${row?peakPct(row):"—"}</td><td><button data-id="${esc(id)}" data-action="review">Review</button> <button data-id="${esc(id)}" data-action="remove">Remove</button></td></tr>`;
    }).join("")+"</tbody></table></div>";
}

async function boot() {
  try {
    setStatus("Loading citywide data…");
    const [meta, boroughs, nta, buildings] = await Promise.all([
      fetch("data/meta.json").then((r) => r.json()),
      fetch("data/boroughs.json").then((r) => r.json()),
      loadGzipJson("data/nta.geojson.gz"),
      loadGzipJson("data/buildings.json.gz"),
    ]);
    state.meta = meta;
    state.boroughs = boroughs;
    state.nta = nta;
    state.buildings = buildings;
    for (const b of boroughs) {
      $("#borough").add(new Option(b.name, String(b.boro)));
    }
    $("#defs-btn").onclick = () => {
      const open = $("#defs").hidden;
      $("#defs").hidden = !open;
      $("#defs-btn").setAttribute("aria-expanded", String(open));
    };
    $("#peak-action").onclick = inspectPeak;
    $("#plot-mode").onchange = () => {
      state.brushed = state.plotZoom = null;
      listPage = 0;
      refresh();
      renderHistory();
    };
    $("#measure").onchange = () => {
      state.measure = $("#measure").value;
      $("#building-order").value = isRate() ? "rate" : "count";
      state.brushed = null;
      state.plotZoom = null;
      refresh();
      renderHistory();
    };
    $("#borough").onchange = () => {
      state.borough = $("#borough").value;
      state.ntaId = null;
      state.brushed = null;
      state.plotZoom = null;
      refresh();
    };
    $("#clear-brush").onclick = () => applyBrush(null);
    function updateList(page) {
      listPage = page;
      renderTopTable(indicesInView());
      $("#plot-panel .table-wrap").scrollTop = 0;
    }
    $("#list-prev").onclick = () => updateList(listPage-1);
    $("#list-next").onclick = () => updateList(listPage+1);
    $("#building-order").onchange = () => updateList(0);
    $("#reset").onclick = resetAll;
    $("#zoom-in").onclick = () => zoomPlotBy(0.7);
    $("#zoom-out").onclick = () => zoomPlotBy(1.4);
    $("#zoom-reset").onclick = () => setPlotZoom(null);
    $("#zoom-brush").onclick = () => zoomPlotToBrush();
    $("#clear-building").onclick = () => { state.selected = null; refresh(); loadDetail(); };
    $("#chips").onclick = (e) => {
      const btn = e.target.closest("[data-dismiss]");
      if (!btn) return;
      const key = btn.dataset.dismiss;
      if (key === "measure") {
        state.measure = "rate_c_5y";
        $("#measure").value = state.measure;
        state.brushed = null;
        state.plotZoom = null;
      }
      if (key === "borough") {
        state.borough = "";
        state.brushed = null;
        state.plotZoom = null;
      }
      if (key === "nta") {
        state.ntaId = null;
        state.brushed = null;
        state.plotZoom = null;
      }
      if (key === "brush") state.brushed = null;
      if (key === "building") state.selected = null;
      $("#borough").value = state.borough;
      refresh();
      if (key === "building") loadDetail();
    };
    $("#top-rows").onclick = (e) => {
      const tr = e.target.closest("tr[data-i]");
      if (tr) {
        selectBuilding(Number(tr.dataset.i));
        $("#top-rows").querySelector("tr.active button")?.focus({preventScroll:true});
      }
    };
    function runSearch() {
      const raw = $("#search").value.trim();
      const q = (raw.includes(" — ") ? raw.split(" — ")[0].trim() : raw).toLowerCase();
      if (!q) return;
      setError("");
      const b = state.buildings;
      let hit = -1;
      for (let i = 0; i < b.id.length; i++) {
        if (String(b.id[i]) === q) { hit = i; break; }
      }
      if (hit < 0) {
        // Prefer addresses that start with the query; otherwise the match with the largest active-measure count.
        let bestStart = -1, bestAny = -1;
        for (let i = 0; i < b.id.length; i++) {
          const addr = b.address[i].toLowerCase();
          if (!addr.includes(q)) continue;
          if (addr.startsWith(q) && (bestStart < 0 || buildingCount(i) > buildingCount(bestStart))) bestStart = i;
          if (bestAny < 0 || buildingCount(i) > buildingCount(bestAny)) bestAny = i;
        }
        hit = bestStart >= 0 ? bestStart : bestAny;
      }
      if (hit >= 0) {
        // Align geography so the selection is not cleared by an empty filter intersection.
        selectBuilding(hit, { alignGeography: true });
        $("#detail-panel").scrollIntoView({ behavior: "smooth", block: "start" });
      } else setError("No eligible building matched that search.");
    }
    $("#search").addEventListener("keydown", (e) => { if (e.key === "Enter") runSearch(); });
    $("#search-btn").addEventListener("click", runSearch);
    $("#search").addEventListener("input", () => {
      const q = $("#search").value.trim().toLowerCase();
      const list = $("#search-list");
      if (q.length < 2 || !state.buildings) { list.innerHTML = ""; return; }
      const b = state.buildings, hits = [];
      for (let i = 0; i < b.id.length; i++) {
        if (String(b.id[i]).startsWith(q) || b.address[i].toLowerCase().includes(q)) hits.push(i);
      }
      hits.sort((a, c) => buildingCount(c) - buildingCount(a));
      list.innerHTML = hits.slice(0, 12).map(i => `<option value="${b.id[i]} — ${esc(b.address[i])}"></option>`).join("");
    });
    $("#history-mode").onchange = renderHistory;
    $("#ev-match").onclick = () => evidencePreset("measure");
    $("#ev-all").onclick = () => evidencePreset("all");
    $("#ev-retry").onclick = drawNotices;
    for (const control of ["#ev-class","#ev-status","#ev-window"]) {
      $(control).onchange = () => {
        if (period && $("#ev-window").value !== "period") {
          period = "";
          $("#ev-period").hidden = true;
          renderHistory();
        }
        state.noticePage = 0;
        drawNotices();
      };
    }
    $("#notice-prev").onclick = () => { state.noticePage--; drawNotices(); };
    $("#notice-next").onclick = () => { state.noticePage++; drawNotices(); };
    bindPlotInteraction();
    initFollow();
    void loadPatterns();
    new ResizeObserver(() => refresh()).observe($("#plot-wrap"));
    refresh();
    setError("");
    setStatus(`Loaded snapshot ${meta.snapshot_date} · ${fmt(meta.eligible.buildings)} eligible buildings · ${fmt(meta.eligible.apartments)} apartments`);
  } catch (err) {
    setError(err.message);
    setStatus("Dataset failed to load");
  }
}

boot();

// Hide hover details when the viewport moves.
for (const eventName of ["scroll", "resize"]) {
  window.addEventListener(eventName, () => {
    const tip = $("#map-tooltip");
    if (tip) tip.hidden = true;
  }, { passive: true, capture: true });
}

