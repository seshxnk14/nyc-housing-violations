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
  noticeTab: "open-c",
  noticePage: 0,
  noticeCache: new Map(),
  timelines: null,
  color: null,
  // Data-space zoom window for the building scatter; null = show full extent.
  plotZoom: null,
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

function measureValue(bIndex, measure = state.measure) {
  const b = state.buildings;
  const units = b.units[bIndex];
  if (measure === "open_c_5y") return b.open_c_5y[bIndex];
  if (measure === "open_c") return b.open_c[bIndex];
  if (measure === "rate_c_5y") return units ? (100 * b.open_c_5y[bIndex]) / units : 0;
  if (measure === "rate_c") return units ? (100 * b.open_c[bIndex]) / units : 0;
  if (measure === "rate_bc_5y") return units ? (100 * b.open_bc_5y[bIndex]) / units : 0;
  return 0;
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
  return measure.startsWith("rate");
}

function indicesInView() {
  const b = state.buildings;
  const out = [];
  for (let i = 0; i < b.id.length; i++) {
    if (state.borough && String(b.boro[i]) !== state.borough) continue;
    if (state.ntaId && b.nta[i] !== state.ntaId) continue;
    out.push(i);
  }
  return out;
}

function setStatus(msg) { $("#status").textContent = msg; }
function setError(msg) {
  $("#error").hidden = !msg;
  $("#error").textContent = msg || "";
}

function renderChips() {
  const chips = [];
  if (state.borough) {
    const name = state.meta.boroughs[state.borough];
    chips.push(["borough", `Borough: ${name}`]);
  }
  if (state.ntaId) {
    const f = state.nta.features.find((x) => x.properties.id === state.ntaId);
    chips.push(["nta", `Neighborhood: ${f ? f.properties.name : state.ntaId}`]);
  }
  if (state.brushed && state.brushed.size) {
    chips.push(["brush", `Brushed buildings: ${fmt(state.brushed.size)}`]);
  }
  if (state.selected != null) {
    chips.push(["building", state.buildings.address[state.selected]]);
  }
  $("#chips").innerHTML = chips.map(([key, label]) =>
    `<span class="chip">${esc(label)}<button type="button" data-dismiss="${key}" aria-label="Remove ${esc(label)}">×</button></span>`
  ).join("");
}

function cityReference() {
  if (state.measure === "rate_c_5y") return state.meta.city.rate_c_5y;
  if (state.measure === "rate_c") return state.meta.city.rate_c;
  if (state.measure === "rate_bc_5y") return state.meta.city.rate_bc_5y;
  if (state.measure === "open_c_5y") return state.meta.city.open_c_5y;
  if (state.measure === "open_c") return state.meta.city.open_c;
  return null;
}

function ntaMetric(props) {
  if (props.apartments === 0 && props.buildings === 0) return null;
  return props[state.measure];
}

function renderMap() {
  const svg = d3.select("#map");
  svg.selectAll("*").remove();
  const width = 640, height = 640;
  const projection = d3.geoMercator().fitSize([width, height], state.nta);
  const path = d3.geoPath(projection);
  const values = state.nta.features.map((f) => ntaMetric(f.properties)).filter((v) => v != null && Number.isFinite(v));
  const max = d3.quantile(values.sort(d3.ascending), 0.95) || 1;
  state.color = d3.scaleSequential(d3.interpolateYlOrRd).domain([0, max]);

  svg.append("g")
    .selectAll("path")
    .data(state.nta.features)
    .join("path")
    .attr("class", (d) => {
      const classes = ["nta"];
      if (d.properties.id === state.ntaId) classes.push("selected");
      if (state.borough && d.properties.boro &&
          d.properties.boro.toUpperCase().replace(" ", "") !==
          state.meta.boroughs[state.borough].toUpperCase().replace(" ", "")) {
        // dim other boroughs when borough filter set — handled via opacity below
      }
      return classes.join(" ");
    })
    .attr("d", path)
    .attr("fill", (d) => {
      const v = ntaMetric(d.properties);
      if (v == null) return "var(--miss)";
      return state.color(Math.min(v, max));
    })
    .attr("opacity", (d) => {
      if (!state.borough) return 1;
      const boroName = state.meta.boroughs[state.borough];
      return d.properties.boro === boroName ? 1 : 0.18;
    })
    .on("click", (event, d) => {
      state.ntaId = state.ntaId === d.properties.id ? null : d.properties.id;
      state.brushed = null;
      state.plotZoom = null;
      refresh();
    })
    .append("title")
    .text((d) => {
      const v = ntaMetric(d.properties);
      const label = v == null ? "No eligible apartments" : (isRate() ? `${v.toFixed(1)} per 100 apts` : fmt(v));
      return `${d.properties.name}\n${label}\n${fmt(d.properties.apartments)} apartments`;
    });

  const legend = isRate()
    ? `Color: ${measureLabel()} · capped at 95th percentile (${max.toFixed(1)}) · city ${cityReference()}`
    : `Color: ${measureLabel()} · capped at 95th percentile (${fmt(Math.round(max))})`;
  $("#map-legend").textContent = legend;
}

function renderKpis(indices) {
  const b = state.buildings;
  let units = 0, openC5 = 0, openC = 0;
  for (const i of indices) {
    units += b.units[i];
    openC5 += b.open_c_5y[i];
    openC += b.open_c[i];
  }
  const rate = units ? (100 * openC5) / units : 0;
  $("#kpis").innerHTML = `
    <div><strong>${fmt(indices.length)}</strong> buildings in view</div>
    <div><strong>${fmt(openC5)}</strong> open Class C (5y)</div>
    <div><strong>${rate.toFixed(1)}</strong> per 100 apts · city ${state.meta.city.rate_c_5y}</div>`;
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

function updateZoomToolbar() {
  const zoomed = !!state.plotZoom;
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

function renderScatter(indices) {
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

  const b = state.buildings;
  const pts = [];
  for (const i of indices) {
    const x = Math.max(b.open_c_5y[i], 0);
    const y = b.units[i] ? (100 * b.open_c_5y[i]) / b.units[i] : 0;
    if (x === 0 && y === 0) continue;
    pts.push({ i, x: Math.max(x, 0.5), y: Math.max(y, 0.05) });
  }

  const left = 52, right = 16, top = 16, bottom = 40;
  const maxX = d3.max(pts, (p) => p.x) || 1;
  const maxY = d3.max(pts, (p) => p.y) || 1;
  const fullX = [0.5, maxX * 1.05];
  const fullY = [0.05, maxY * 1.05];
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
  ctx.fillText("Open Class C count, last 5 years →", (left + cssW - right) / 2, cssH - 4);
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

  const brushed = state.brushed;
  const r = pts.length > 40000 ? 1.6 : pts.length > 15000 ? 2.0 : 2.4;
  for (const p of pts) {
    if (p.x < domainX[0] || p.x > domainX[1] || p.y < domainY[0] || p.y > domainY[1]) continue;
    const active = !brushed || brushed.has(p.i);
    ctx.fillStyle = active ? "rgba(15,92,87,0.38)" : "rgba(15,92,87,0.05)";
    if (state.selected === p.i) ctx.fillStyle = "#c2410c";
    ctx.beginPath();
    ctx.arc(xScale(p.x), yScale(p.y), state.selected === p.i ? 5 : r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  canvas._scales = { xScale, yScale, pts, left, right, top, bottom, cssW, cssH, fullX, fullY };
  canvas.style.cursor = state.plotZoom ? "grab" : "crosshair";
  updateZoomToolbar();
  renderTopTable(indices);
}

function renderTopTable(indices) {
  const b = state.buildings;
  const minUnits = state.meta.guards.rate_ranking_min_apartments;
  const rows = indices
    .filter((i) => b.units[i] >= minUnits && b.open_c_5y[i] > 0)
    .map((i) => ({ i, rate: (100 * b.open_c_5y[i]) / b.units[i], count: b.open_c_5y[i] }))
    .sort((a, c) => c.rate - a.rate || c.count - a.count)
    .slice(0, 25);
  $("#top-rows").innerHTML = rows.map(({ i, rate, count }) => `
    <tr data-i="${i}" class="${state.selected === i ? "active" : ""}">
      <td>${esc(b.address[i])}<br><small>${esc(state.meta.boroughs[b.boro[i]])} · ID ${b.id[i]}</small></td>
      <td>${fmt(b.units[i])}</td>
      <td>${fmt(count)}</td>
      <td>${rate.toFixed(1)}</td>
    </tr>`).join("") || `<tr><td colspan="4">No buildings with ≥${minUnits} apartments and open Class C (5y) in this view.</td></tr>`;
}

function selectBuilding(index) {
  state.selected = index;
  state.noticePage = 0;
  refresh();
  loadDetail();
}

async function loadDetail() {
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
  const rate = b.units[i] ? (100 * b.open_c_5y[i]) / b.units[i] : 0;
  $("#clear-building").hidden = false;
  $("#detail-body").hidden = false;
  $("#detail-title").textContent = b.address[i];
  $("#detail-meta").textContent =
    `${state.meta.boroughs[b.boro[i]]} · Building ID ${b.id[i]} · ${fmt(b.units[i])} apartments` +
    (b.nycha[i] ? " · NYCHA" : "");
  $("#detail-metrics").innerHTML = `
    <div><strong>${fmt(b.open_c_5y[i])}</strong><span>Open Class C (5y)</span></div>
    <div><strong>${rate.toFixed(1)}</strong><span>Per 100 apartments</span></div>
    <div><strong>${fmt(b.open_c[i])}</strong><span>Open Class C (any age)</span></div>
    <div><strong>${fmt(b.dates_bc_since_base[i])}</strong><span>Dates with B/C since 2012-10-01</span></div>`;

  drawContext(i, rate);
  await drawTimeline(i);
  await drawNotices();
}

function drawContext(index, rate) {
  const canvas = $("#context");
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  const b = state.buildings;
  const pool = indicesInView().filter((i) => b.units[i] >= 20);
  const rates = pool.map((i) => (b.units[i] ? (100 * b.open_c_5y[i]) / b.units[i] : 0));
  const max = d3.max(rates) || 1;
  const bins = d3.bin().domain([0, max]).thresholds(30)(rates);
  const x = d3.scaleLinear().domain([0, max]).range([40, w - 10]);
  const y = d3.scaleLinear().domain([0, d3.max(bins, (bin) => bin.length) || 1]).range([h - 24, 10]);
  ctx.fillStyle = "#c5d5d8";
  for (const bin of bins) {
    const x0 = x(bin.x0), x1 = x(bin.x1);
    ctx.fillRect(x0, y(bin.length), Math.max(1, x1 - x0 - 1), h - 24 - y(bin.length));
  }
  ctx.strokeStyle = "#c2410c";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(x(rate), 8);
  ctx.lineTo(x(rate), h - 24);
  ctx.stroke();
  ctx.fillStyle = "#3f4f4d";
  ctx.font = "11px sans-serif";
  ctx.fillText("0", 40, h - 8);
  ctx.fillText(max.toFixed(0), w - 36, h - 8);

  const below = rates.filter((r) => r <= rate).length;
  const pct = pool.length ? Math.round((100 * below) / pool.length) : 0;
  $("#percentile").textContent =
    `${rate.toFixed(1)} per 100 apartments · about the ${pct}th percentile among ${fmt(pool.length)} buildings with ≥20 apartments in the current view.`;
}

async function ensureTimelines() {
  if (state.timelines) return;
  state.timelines = await loadGzipJson("data/timelines_top.json.gz");
}

async function drawTimeline(index) {
  const id = state.buildings.id[index];
  await ensureTimelines();
  let rows = state.timelines[id] || state.timelines[String(id)];
  if (!rows) {
    // Build a coarse timeline from notices if shard available.
    const notices = await ensureNotices(id);
    if (notices) {
      const map = new Map();
      for (const n of notices) {
        const day = n[2];
        if (!day || day < state.meta.coverage_base_date) continue;
        const key = day + "|" + n[1];
        const cur = map.get(key) || [day, n[1], 0, 0];
        cur[2] += 1;
        cur[3] += n[3];
        map.set(key, cur);
      }
      rows = [...map.values()].sort((a, c) => a[0].localeCompare(c[0]));
    }
  }
  const host = $("#timeline");
  if (!rows || !rows.length) {
    host.innerHTML = `<p class="empty">Timeline not precomputed for this building yet. Open notices below for dated evidence.</p>`;
    return;
  }
  const byDay = d3.rollup(rows, (v) => d3.sum(v, (d) => d[2]), (d) => d[0]);
  const days = [...byDay.keys()].sort();
  const counts = days.map((d) => byDay.get(d));
  const peak = d3.max(counts) || 1;
  const width = Math.max(900, days.length * 3);
  const x = d3.scaleBand().domain(days).range([40, width - 10]).padding(0.1);
  const y = d3.scaleLinear().domain([0, peak]).range([150, 16]);
  let svg = `<svg viewBox="0 0 ${width} 180" role="img" aria-label="Inspection timeline">`;
  for (let i = 0; i <= 4; i++) {
    const v = peak * i / 4, yy = y(v);
    svg += `<line x1="40" x2="${width - 10}" y1="${yy}" y2="${yy}" stroke="#e1e7e2"/><text x="34" y="${yy + 4}" text-anchor="end" font-size="11" fill="#3f4f4d">${Math.round(v)}</text>`;
  }
  days.forEach((day, idx) => {
    const h = 150 - y(counts[idx]);
    svg += `<rect tabindex="0" data-day="${day}" x="${x(day)}" y="${y(counts[idx])}" width="${Math.max(1, x.bandwidth())}" height="${h}" fill="#0f5c57"><title>${day}: ${counts[idx]} records</title></rect>`;
  });
  svg += `<text x="40" y="172" font-size="11" fill="#3f4f4d">${days[0]}</text>`;
  svg += `<text x="${width - 10}" y="172" text-anchor="end" font-size="11" fill="#3f4f4d">${days[days.length - 1]}</text>`;
  svg += "</svg>";
  host.innerHTML = svg;
  host.onclick = (e) => {
    const node = e.target.closest("[data-day]");
    if (!node) return;
    $("#date-detail").textContent = `${node.dataset.day} · ${fmt(byDay.get(node.dataset.day))} records documented`;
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
      state.noticeCache.set(key, null);
    }
  }
  const payload = state.noticeCache.get(key);
  if (!payload) return null;
  return payload[String(buildingId)] || payload[buildingId] || null;
}

async function drawNotices() {
  if (state.selected == null) return;
  const id = state.buildings.id[state.selected];
  $("#notices").innerHTML = `<p class="empty">Loading notices…</p>`;
  const notices = await ensureNotices(id);
  if (!notices) {
    $("#notices").innerHTML = `<p class="empty">Notice shards are not in this build yet. Re-run <code>python3 -m pipeline.export_site --notices</code>, or use the timeline and metrics above.</p>`;
    $("#notice-page").textContent = "";
    $("#notice-prev").disabled = $("#notice-next").disabled = true;
    return;
  }
  let rows = notices;
  if (state.noticeTab === "open-c") {
    rows = notices.filter((n) => n[1] === "C" && n[3] === 1);
  }
  rows = [...rows].sort((a, c) => String(c[2]).localeCompare(String(a[2])) || c[0] - a[0]);
  const pageSize = 30;
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  state.noticePage = Math.min(state.noticePage, pages - 1);
  const slice = rows.slice(state.noticePage * pageSize, state.noticePage * pageSize + pageSize);
  $("#notices").innerHTML = slice.map((n) => `
    <article class="notice">
      <div class="notice-head">
        <strong>${esc(n[2] || "Date unavailable")}</strong>
        <span class="tag">Class ${esc(n[1])}</span>
        <span class="tag ${n[3] ? "open" : ""}">${n[3] ? "Recorded open" : "Recorded closed"}</span>
        <span>Violation ${esc(n[0])}</span>
      </div>
      <p>${esc(n[11])}</p>
      <div class="sub">${esc(n[4])} · Status date ${esc(n[5] || "Unavailable")} · ${esc(n[6] || "Notice type unavailable")}<br>
      Apartment: ${esc(n[8] || "Not specified")} · Order ${esc(n[7] || "—")} · Issued ${esc(n[10] || "Unavailable")}</div>
    </article>`).join("") || `<p class="empty">No notices in this tab.</p>`;
  $("#notice-page").textContent = `${fmt(rows.length)} notices · Page ${rows.length ? state.noticePage + 1 : 0} / ${pages}`;
  $("#notice-prev").disabled = state.noticePage === 0;
  $("#notice-next").disabled = state.noticePage >= pages - 1;
}

function refresh() {
  const indices = indicesInView();
  renderChips();
  renderMap();
  renderKpis(indices);
  renderScatter(indices);
  const scope = [
    state.borough ? state.meta.boroughs[state.borough] : "All NYC",
    state.ntaId ? "filtered neighborhood" : null,
  ].filter(Boolean).join(" · ");
  setStatus(`${scope} · ${fmt(indices.length)} eligible buildings · measure: ${measureLabel()}`);
  if (state.selected != null && !indices.includes(state.selected)) {
    // Keep selection visible even if filtered out of plot population? Clear is clearer.
    state.selected = null;
    loadDetail();
  }
}

function resetAll() {
  state.borough = "";
  state.ntaId = null;
  state.brushed = null;
  state.selected = null;
  state.plotZoom = null;
  state.measure = "rate_c_5y";
  $("#measure").value = state.measure;
  $("#borough").value = "";
  $("#search").value = "";
  refresh();
  loadDetail();
}

function bindPlotInteraction() {
  const canvas = $("#plot");
  const brushEl = $("#brush-rect");
  let drag = null;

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
    const mode = e.shiftKey ? "brush" : (state.plotZoom ? "pan" : "brush");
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
      renderScatter(indicesInView());
    }
  });

  window.addEventListener("mouseup", (e) => {
    if (!drag || !canvas._scales) { drag = null; hideBrush(); return; }
    const { xScale, yScale, pts, fullX, fullY } = canvas._scales;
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
      if (best) selectBuilding(best.i);
      drag = null;
      canvas.style.cursor = state.plotZoom ? "grab" : "crosshair";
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
      state.brushed = brushed.size ? brushed : null;
      drag = null;
      refresh();
      return;
    }

    // Pan end — already applied live; clamp once more.
    if (drag.mode === "pan" && state.plotZoom) {
      state.plotZoom = clampPlotZoom(state.plotZoom, fullX, fullY);
      updateZoomToolbar();
      refresh();
    }
    drag = null;
    canvas.style.cursor = state.plotZoom ? "grab" : "crosshair";
  });

  canvas.addEventListener("mousemove", (e) => {
    if (drag || !canvas._scales) return;
    const tip = $("#plot-tooltip");
    const { x: mx, y: my, rect } = localXY(e);
    const { xScale, yScale, pts } = canvas._scales;
    let best = null, bestD = 36;
    for (const p of pts) {
      const dx = xScale(p.x) - mx, dy = yScale(p.y) - my;
      const d = dx * dx + dy * dy;
      if (d < bestD) { bestD = d; best = p; }
    }
    if (!best) { tip.hidden = true; return; }
    const b = state.buildings;
    const rate = b.units[best.i] ? (100 * b.open_c_5y[best.i]) / b.units[best.i] : 0;
    tip.hidden = false;
    tip.innerHTML = `<strong>${esc(b.address[best.i])}</strong><br>${fmt(b.open_c_5y[best.i])} open Class C (5y) · ${rate.toFixed(1)} / 100 apts`;
    tip.style.left = Math.min(mx + 12, rect.width - 220) + "px";
    tip.style.top = Math.max(0, my - 48) + "px";
  });
  canvas.addEventListener("mouseleave", () => { $("#plot-tooltip").hidden = true; });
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
    $("#measure").onchange = () => { state.measure = $("#measure").value; refresh(); };
    $("#borough").onchange = () => {
      state.borough = $("#borough").value;
      state.ntaId = null;
      state.brushed = null;
      state.plotZoom = null;
      refresh();
    };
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
      if (key === "borough") { state.borough = ""; state.plotZoom = null; }
      if (key === "nta") { state.ntaId = null; state.plotZoom = null; }
      if (key === "brush") state.brushed = null;
      if (key === "building") state.selected = null;
      $("#borough").value = state.borough;
      refresh();
      if (key === "building") loadDetail();
    };
    $("#top-rows").onclick = (e) => {
      const tr = e.target.closest("tr[data-i]");
      if (tr) selectBuilding(Number(tr.dataset.i));
    };
    $("#search").addEventListener("keydown", (e) => {
      if (e.key !== "Enter") return;
      const q = $("#search").value.trim().toLowerCase();
      if (!q) return;
      setError("");
      const b = state.buildings;
      let hit = -1;
      for (let i = 0; i < b.id.length; i++) {
        if (String(b.id[i]) === q) { hit = i; break; }
      }
      if (hit < 0) {
        // Prefer addresses that start with the query; otherwise the match with the largest 5y Class C backlog.
        let bestStart = -1, bestAny = -1;
        for (let i = 0; i < b.id.length; i++) {
          const addr = b.address[i].toLowerCase();
          if (!addr.includes(q)) continue;
          if (addr.startsWith(q) && (bestStart < 0 || b.open_c_5y[i] > b.open_c_5y[bestStart])) bestStart = i;
          if (bestAny < 0 || b.open_c_5y[i] > b.open_c_5y[bestAny]) bestAny = i;
        }
        hit = bestStart >= 0 ? bestStart : bestAny;
      }
      if (hit >= 0) {
        // Keep the current geographic context; only select the building.
        selectBuilding(hit);
        refresh();
        $("#detail-panel").scrollIntoView({ behavior: "smooth", block: "start" });
      } else setError("No eligible building matched that search.");
    });
    $("#tab-open-c").onclick = () => {
      state.noticeTab = "open-c";
      $("#tab-open-c").setAttribute("aria-selected", "true");
      $("#tab-all").setAttribute("aria-selected", "false");
      state.noticePage = 0;
      drawNotices();
    };
    $("#tab-all").onclick = () => {
      state.noticeTab = "all";
      $("#tab-all").setAttribute("aria-selected", "true");
      $("#tab-open-c").setAttribute("aria-selected", "false");
      state.noticePage = 0;
      drawNotices();
    };
    $("#notice-prev").onclick = () => { state.noticePage--; drawNotices(); };
    $("#notice-next").onclick = () => { state.noticePage++; drawNotices(); };
    bindPlotInteraction();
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
