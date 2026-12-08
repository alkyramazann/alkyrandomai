/* GridSense AI front end: hash router + Plotly charts. No build step. */
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = (v, d = 1) => v == null ? "–" : Number(v).toLocaleString(undefined, {maximumFractionDigits: d});
const COLORS = {coal:"#5B6B82", oil:"#3A475C", gas:"#8497B3", nuclear:"#9B8CF2", hydro:"#1397B5", bio_other:"#3DDC97", wind:"#2DD4F0", solar:"#B8E655"};
const ORDER = ["coal","oil","gas","nuclear","hydro","bio_other","wind","solar"];
const SRCCOL = {coal:"coal_electricity", gas:"gas_electricity", oil:"oil_electricity", nuclear:"nuclear_electricity", hydro:"hydro_electricity", wind:"wind_electricity", solar:"solar_electricity", bio_other:"bio_other_electricity"};
const PALETTE = ["#2DD4F0","#3DDC97","#F2B84B","#9B8CF2","#F07A7A","#B8E655","#8497B3","#1397B5"];
let META = null, COUNTRIES = [];

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) { let m = `Request failed (${r.status})`; try { m = (await r.json()).detail || m; } catch {} throw new Error(typeof m === "string" ? m : JSON.stringify(m)); }
  return r.json();
}
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => t.hidden = true, 3500); }
const skeleton = el => el.innerHTML = '<div class="skeleton"></div>';
const fail = (el, e) => el.innerHTML = `<div class="error">${esc(e.message)}</div>`;

/* ---------- Plotly helpers ---------- */
const base = (o = {}) => Object.assign({paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)",
  font:{family:"IBM Plex Sans, system-ui, sans-serif", color:"#8393AD", size:12}, margin:{l:52,r:14,t:10,b:36},
  xaxis:{gridcolor:"#14233A", zerolinecolor:"#1A2A42"}, yaxis:{gridcolor:"#14233A", zerolinecolor:"#1A2A42"},
  legend:{orientation:"h", y:-0.18, font:{size:11}}, hoverlabel:{bgcolor:"#0F1B2E", bordercolor:"#1A2A42", font:{color:"#E9EFF8"}}}, o);
const plot = (el, data, layout = {}) => Plotly.react(typeof el === "string" ? $(el) : el, data, base(layout), {displayModeBar:false, responsive:true});
const nz = a => a.map(v => v ?? 0);

function stackTraces(ts) {
  return ORDER.map(s => ({x:ts.years, y:nz(ts[SRCCOL[s]]), name:META.sources[s], stackgroup:"one", mode:"lines",
    line:{width:.5, color:COLORS[s]}, fillcolor:COLORS[s], hovertemplate:"%{y:,.0f} TWh"}));
}
function kpiHTML(kpis, year) {
  const good = {renewables_share_elec:1, low_carbon_share_elec:1, carbon_intensity_elec:-1};
  return `<div class="kpis">${kpis.map(k => {
    const g = good[k.key], cls = k.change == null || !g ? "" : (k.change * g > 0 ? "good" : "bad");
    const ch = k.change == null ? "no prior-year value" : `${k.change > 0 ? "+" : ""}${fmt(k.change, 1)}${k.change_unit} vs ${year - 1}`;
    return `<div class="kpi"><div class="l">${esc(k.label)}</div><div class="v">${fmt(k.value, k.unit === "%" ? 1 : 0)} <small>${esc(k.unit)}</small></div><div class="d ${cls}">${ch}</div></div>`;
  }).join("")}</div>`;
}
const card = (title, sub, id, h = 340) => `<div class="card"><h3>${title}</h3><p class="sub">${sub || ""}</p><div id="${id}" class="chart" style="height:${h}px"></div></div>`;

function fillCountrySelect(sel, {aggregates = true, blank = null} = {}) {
  const opt = c => `<option value="${esc(c.name)}">${esc(c.name)}</option>`;
  const agg = COUNTRIES.filter(c => c.aggregate), cty = COUNTRIES.filter(c => !c.aggregate);
  sel.innerHTML = (blank ? `<option value="">${blank}</option>` : "") +
    (aggregates ? `<optgroup label="World and regions">${agg.map(opt).join("")}</optgroup>` : "") +
    `<optgroup label="Countries">${cty.map(opt).join("")}</optgroup>`;
}

/* ---------- Router ---------- */
const pages = {home:{init:initHome}, dashboard:{init:initDashboard, show:showDashboard}, explorer:{init:initExplorer}, forecast:{init:initForecast}, data:{init:initData}};
const inited = {};
async function route() {
  const [, page = "home", sub] = location.hash.replace("#", "").split("/");
  const key = pages[page || "home"] ? (page || "home") : "home";
  $$(".page").forEach(p => p.hidden = p.id !== `page-${key}`);
  $$("[data-nav]").forEach(a => a.classList.toggle("on", a.dataset.nav === key));
  if (!META) return;
  if (!inited[key]) { inited[key] = true; await pages[key].init(); }
  pages[key].show?.(sub);
  window.scrollTo({top:0});
}
window.addEventListener("hashchange", route);

/* ---------- Home ---------- */
async function initHome() {
  try {
    const o = await api("/api/overview?country=World");
    plot("#hero-chart", stackTraces(o.timeseries), {hovermode:"x unified", margin:{l:48,r:8,t:6,b:34}, legend:{orientation:"h", y:-0.2, font:{size:10}}});
    const k = Object.fromEntries(o.kpis.map(x => [x.key, x]));
    $("#home-stats").innerHTML = [
      ["electricity_generation", "TWh generated worldwide", 0], ["renewables_share_elec", "% from renewables", 1],
      ["low_carbon_share_elec", "% from low-carbon sources", 1], ["carbon_intensity_elec", "gCO2 per kWh generated", 0]]
      .map(([key, label, d]) => `<div><div class="stat-v">${fmt(k[key].value, d)}</div><div class="stat-l">${label}, ${o.year}</div></div>`).join("");
  } catch (e) { fail($("#hero-chart"), e); }
  const d = META.dataset;
  $("#home-data").innerHTML = `<p><b>${esc(d.name)}</b> (${esc(d.license)}), compiled from ${esc(d.upstream)}. Units: ${esc(d.units)}. Coverage: ${META.year_min}–${META.year_max}, annual.</p>
  <ul><li>Forecast and anomaly models use annual series, so they are best read as trend guidance, not short-term grid operations.</li>
  <li>Carbon intensity covers emissions from generation. Life-cycle reference values come from IPCC AR5 medians and are shown separately.</li>
  <li>Latest years can be provisional and some countries report with gaps. Every chart shows only what the source contains.</li>
  <li>Full origin, units and limitations are documented in <code>DATASETS.md</code>.</li></ul>`;
}

/* ---------- Dashboard ---------- */
let dashTab = "overview";
async function initDashboard() {
  fillCountrySelect($("#dash-country")); $("#dash-country").value = "World";
  $("#dash-country").onchange = () => renderDash();
  $$("#dash-tabs button").forEach(b => b.onclick = () => { location.hash = `#/dashboard/${b.dataset.tab}`; });
}
function showDashboard(sub) { dashTab = ["overview","renewables","carbon","anomalies"].includes(sub) ? sub : "overview"; renderDash(); }
async function renderDash() {
  $$("#dash-tabs button").forEach(b => { b.classList.toggle("on", b.dataset.tab === dashTab); b.setAttribute("aria-selected", b.dataset.tab === dashTab); });
  const c = $("#dash-country").value, body = $("#dash-body"); skeleton(body);
  try { await ({overview:dOverview, renewables:dRenewables, carbon:dCarbon, anomalies:dAnomalies})[dashTab](c, body); }
  catch (e) { fail(body, e); }
}
async function dOverview(c, body) {
  const o = await api(`/api/overview?country=${encodeURIComponent(c)}`);
  const ts = o.timeseries;
  body.innerHTML = kpiHTML(o.kpis, o.year) +
    `<div class="grid2">${card("Generation by source", `${esc(o.country)}, TWh per year`, "ov-stack")}${card(`Generation mix in ${o.year}`, "Share of generation by source", "ov-mix")}</div>` +
    `<div class="grid2">${card("Generation and demand", "TWh per year; demand includes net imports where reported", "ov-gd", 300)}${card(`Largest producers, ${o.year}`, "Generation in TWh; bar colour shows renewables share", "ov-top", 300)}</div>`;
  plot("#ov-stack", stackTraces(ts), {hovermode:"x unified"});
  const mix = o.mix.filter(m => m.twh > 0);
  plot("#ov-mix", [{type:"pie", hole:.6, labels:mix.map(m => m.label), values:mix.map(m => m.twh), marker:{colors:mix.map(m => COLORS[m.source])}, textinfo:"percent", sort:false, hovertemplate:"%{label}: %{value:,.0f} TWh<extra></extra>"}], {margin:{l:10,r:10,t:10,b:10}, legend:{orientation:"v", x:1}});
  plot("#ov-gd", [{x:ts.years, y:ts.electricity_generation, name:"Generation", line:{color:"#2DD4F0", width:2.5}}, {x:ts.years, y:ts.electricity_demand, name:"Demand", line:{color:"#3DDC97", width:2, dash:"dot"}}], {hovermode:"x unified"});
  const t = o.top_producers.slice().reverse();
  plot("#ov-top", [{type:"bar", orientation:"h", y:t.map(r => r.country), x:t.map(r => r.electricity_generation), marker:{color:t.map(r => r.renewables_share_elec ?? 0), colorscale:[[0,"#3A475C"],[1,"#3DDC97"]], cmin:0, cmax:100, colorbar:{title:"Renew. %", thickness:8, len:.8}}, hovertemplate:"%{y}: %{x:,.0f} TWh<extra></extra>"}], {margin:{l:110,r:10,t:6,b:30}});
}
async function dRenewables(c, body) {
  const [r, rk] = await Promise.all([api(`/api/renewables?country=${encodeURIComponent(c)}`), api("/api/renewables/ranking")]);
  const s = r.series, g = r.cagr_5y_pct;
  body.innerHTML = `<div class="pills">${["solar","wind","hydro","renewables","fossil"].map(k => `<div class="pill">${k === "renewables" ? "All renewables" : k[0].toUpperCase() + k.slice(1)} 5-year growth<b>${g[k] == null ? "n/a" : (g[k] > 0 ? "+" : "") + fmt(g[k], 1) + "% a year"}</b></div>`).join("")}</div>
  <div class="grid2">${card("Source shares of generation", `${esc(r.country)}, % of electricity`, "rn-share")}${card("Renewable sources in absolute terms", "TWh per year", "rn-abs")}</div>
  <div class="grid2">${card(`Highest renewable share, ${rk.year}`, `Countries generating at least ${rk.min_twh} TWh`, "rn-top", 420)}${card("Fastest 10-year gains in renewable share", "Percentage points, same country set", "rn-fast", 420)}</div>`;
  const L = (k, n, col, d) => ({x:s.years, y:s[k], name:n, line:{color:col, width:2.2, dash:d}, connectgaps:false});
  plot("#rn-share", [L("renewables_share_elec","Renewables","#3DDC97"), L("fossil_share_elec","Fossil","#8497B3"), L("nuclear_share_elec","Nuclear","#9B8CF2"), L("solar_share_elec","Solar","#B8E655","dot"), L("wind_share_elec","Wind","#2DD4F0","dot")], {hovermode:"x unified", yaxis:{ticksuffix:"%", gridcolor:"#14233A"}});
  plot("#rn-abs", ["hydro","wind","solar","bio_other"].map(k => L(SRCCOL[k], META.sources[k], COLORS[k])), {hovermode:"x unified"});
  const bar = (rows, key, col, suffix) => { const t = rows.slice().reverse(); return [{type:"bar", orientation:"h", y:t.map(x => x.country), x:t.map(x => x[key]), marker:{color:col}, hovertemplate:"%{y}: %{x:.1f}" + suffix + "<extra></extra>"}]; };
  plot("#rn-top", bar(rk.top_share, "renewables_share_elec", "#3DDC97", "%"), {margin:{l:120,r:10,t:6,b:30}});
  plot("#rn-fast", bar(rk.fastest_growth, "change_10y", "#2DD4F0", " pp"), {margin:{l:120,r:10,t:6,b:30}});
}
async function dCarbon(c, body) {
  const [k, rk] = await Promise.all([api(`/api/carbon?country=${encodeURIComponent(c)}`), api("/api/carbon/ranking")]);
  const s = k.series, sm = k.summary;
  body.innerHTML = (sm.latest ? `<div class="pills"><div class="pill">Latest intensity (${sm.latest_year})<b>${fmt(sm.latest, 0)} gCO2/kWh</b></div><div class="pill">Peak (${sm.peak_year})<b>${fmt(sm.peak, 0)} gCO2/kWh</b></div><div class="pill">Change since 2000<b>${sm.change_since_2000_pct == null ? "n/a" : fmt(sm.change_since_2000_pct, 0) + "%"}</b></div></div>` : `<p class="empty">No carbon intensity data for this selection.</p>`) +
  `<div class="grid2">${card("Carbon intensity of electricity", `${esc(k.country)}, grams CO2 per kWh generated`, "cb-int")}${card("Estimated emissions from generation", "Intensity × generation, million tonnes CO2", "cb-em")}</div>
  <div class="grid2">${card("Life-cycle reference by technology", "IPCC AR5 median gCO2e/kWh, for context only", "cb-ref", 300)}${card(`Cleanest and dirtiest grids, ${rk.year}`, `Countries generating at least ${rk.min_twh} TWh, gCO2/kWh`, "cb-rank", 300)}</div>
  <p class="src">${esc(k.note)}</p>`;
  plot("#cb-int", [{x:s.years, y:s.carbon_intensity_elec, line:{color:"#F2B84B", width:2.5}, name:"gCO2/kWh"}], {hovermode:"x unified", showlegend:false});
  plot("#cb-em", [{x:s.years, y:s.emissions_mt, fill:"tozeroy", line:{color:"#2DD4F0", width:2}, fillcolor:"rgba(45,212,240,.15)", name:"MtCO2"}], {hovermode:"x unified", showlegend:false});
  const ref = Object.entries(k.lifecycle_reference);
  plot("#cb-ref", [{type:"bar", x:ref.map(r => r[0]), y:ref.map(r => r[1]), marker:{color:ref.map(r => r[1] > 400 ? "#5B6B82" : "#3DDC97")}, hovertemplate:"%{x}: %{y} g/kWh<extra></extra>"}], {margin:{l:44,r:8,t:6,b:70}});
  const rows = [...rk.cleanest.slice(0, 8), ...rk.dirtiest.slice(0, 8).reverse()];
  plot("#cb-rank", [{type:"bar", orientation:"h", y:rows.map(r => r.country), x:rows.map(r => r.carbon_intensity_elec), marker:{color:rows.map((r, i) => i < 8 ? "#3DDC97" : "#F07A7A")}, hovertemplate:"%{y}: %{x:.0f} g/kWh<extra></extra>"}], {margin:{l:110,r:10,t:6,b:30}, yaxis:{autorange:"reversed"}});
}
async function dAnomalies(c, body) {
  const metric = dAnomalies.metric || "electricity_demand", th = dAnomalies.th || 2.5;
  const [a, g] = await Promise.all([api(`/api/anomalies?country=${encodeURIComponent(c)}&metric=${metric}&threshold=${th}`).catch(e => ({error:e.message})), api(`/api/anomalies/global?metric=${metric}`)]);
  const ctl = `<div class="card"><div class="controls"><label class="field">Series <select id="an-metric"><option value="electricity_demand">Electricity demand</option><option value="electricity_generation">Electricity generation</option></select></label>
    <label class="field grow">Sensitivity: flag changes beyond ${th} robust standard deviations<input type="range" id="an-th" min="1.5" max="5" step=".5" value="${th}"></label></div>
    <p class="sub">Method: year-on-year change minus its local trend, scaled by a robust spread estimate, cross-checked with an Isolation Forest. Lower thresholds flag more years.</p></div>`;
  let main = "";
  if (a.error) main = `<div class="card"><p class="empty">${esc(a.error)}</p></div>`;
  else main = card(`${esc(a.country)}: ${a.metric.replace("electricity_", "")} with flagged years`, "TWh per year; markers show detected anomalies", "an-chart") +
    `<div class="card"><h3>${a.anomalies.length ? a.anomalies.length + " anomalies detected" : "No anomalies at this sensitivity"}</h3>${a.anomalies.map(x => `<div class="anom ${x.kind === "drop" ? "drop-k" : ""}"><b>${x.year}: unexpected ${x.kind} (${x.yoy_pct > 0 ? "+" : ""}${fmt(x.yoy_pct, 1)}%)</b><span class="tag">${x.severity}</span>${x.iso_forest_agrees ? '<span class="tag">confirmed by Isolation Forest</span>' : ""}<p>${esc(x.explanation)}</p></div>`).join("")}<p class="src">${esc(a.note)}</p></div>`;
  const gt = `<div class="card"><h3>Largest anomalies worldwide</h3><p class="sub">Countries above 5 TWh, threshold ${g.threshold}. ${g.total} found in total.</p><div class="tbl"><table><tr><th>Country</th><th>Year</th><th>Change</th><th>Score</th></tr>${g.anomalies.map(x => `<tr><td><a href="#" data-pick="${esc(x.country)}">${esc(x.country)}</a></td><td>${x.year}</td><td>${x.yoy_pct > 0 ? "+" : ""}${fmt(x.yoy_pct, 1)}%</td><td>${fmt(x.z, 1)}</td></tr>`).join("")}</table></div></div>`;
  body.innerHTML = ctl + main + gt;
  $("#an-metric").value = metric;
  $("#an-metric").onchange = e => { dAnomalies.metric = e.target.value; renderDash(); };
  $("#an-th").onchange = e => { dAnomalies.th = +e.target.value; renderDash(); };
  $$("[data-pick]", body).forEach(l => l.onclick = e => { e.preventDefault(); $("#dash-country").value = l.dataset.pick; renderDash(); });
  if (!a.error) {
    const hit = a.anomalies, s = a.series;
    plot("#an-chart", [{x:s.years, y:s.values, name:"TWh", line:{color:"#2DD4F0", width:2.2}}, {x:hit.map(h => h.year), y:hit.map(h => h.value), mode:"markers", name:"Anomaly", marker:{size:12, color:hit.map(h => h.kind === "drop" ? "#F07A7A" : "#F2B84B"), line:{color:"#050A12", width:2}}, hovertemplate:"%{x}: %{y:,.1f} TWh<extra>anomaly</extra>"}], {hovermode:"closest"});
  }
}

/* ---------- Explorer ---------- */
const sel = [];
async function initExplorer() {
  const mm = Object.entries(META.metrics);
  for (const id of ["#map-metric", "#cmp-metric"]) $(id).innerHTML = mm.map(([k, v]) => `<option value="${k}">${esc(v.label)} (${esc(v.unit)})</option>`).join("");
  $("#map-metric").value = "renewables_share_elec"; $("#cmp-metric").value = "electricity_generation";
  $("#map-year").max = META.year_max; $("#map-year").value = Math.min(2023, META.year_max);
  fillCountrySelect($("#add-country"), {aggregates: false, blank: "Choose…"});
  $("#map-metric").onchange = drawMap; $("#cmp-metric").onchange = drawCompare;
  $("#map-year").oninput = e => $("#map-year-label").textContent = e.target.value;
  $("#map-year").onchange = drawMap;
  $("#add-country").onchange = e => { if (e.target.value) addCountry(e.target.value); e.target.value = ""; };
  ["United States", "China", "Germany"].forEach(n => COUNTRIES.some(c => c.name === n) && sel.push(n));
  $("#map-year-label").textContent = $("#map-year").value;
  await drawMap(); renderChips(); drawCompare(); drawProfile();
}
async function drawMap() {
  const m = $("#map-metric").value, y = $("#map-year").value, el = $("#map");
  try {
    const d = await api(`/api/map?metric=${m}&year=${y}`);
    await Plotly.react(el, [{type:"choropleth", locations:d.data.map(r => r.iso), z:d.data.map(r => r.value), text:d.data.map(r => r.country),
      colorscale:[[0,"#0E2238"],[.5,"#1397B5"],[1,"#3DDC97"]], marker:{line:{color:"#050A12", width:.4}},
      colorbar:{title:{text:d.unit, side:"right"}, thickness:10, len:.7, tickfont:{color:"#8393AD"}, titlefont:{color:"#8393AD"}},
      hovertemplate:"<b>%{text}</b><br>" + d.label + ": %{z:,.1f} " + d.unit + "<extra></extra>"}],
      base({margin:{l:0,r:0,t:0,b:0}, geo:{bgcolor:"rgba(0,0,0,0)", showframe:false, showcoastlines:false, projection:{type:"natural earth"}, landcolor:"#0F1B2E", showland:true, showcountries:false, lakecolor:"#050A12"}}), {displayModeBar:false, responsive:true, topojsonURL:"/vendor/topojson/"});
    el.removeAllListeners?.("plotly_click");
    el.on("plotly_click", ev => { const p = ev.points[0]; if (p) addCountry(p.text); });
  } catch (e) { fail(el, e); }
}
function addCountry(name) {
  if (sel.includes(name)) return toast(`${name} is already selected`);
  if (sel.length >= 6) return toast("You can compare up to 6 countries");
  sel.push(name); renderChips(); drawCompare(); drawProfile();
}
function renderChips() {
  $("#chips").innerHTML = sel.length ? sel.map((n, i) => `<span class="chip">${esc(n)}<button aria-label="Remove ${esc(n)}" data-i="${i}">×</button></span>`).join("") : '<span class="src">Click a country on the map to start.</span>';
  $$("#chips button").forEach(b => b.onclick = () => { sel.splice(+b.dataset.i, 1); renderChips(); drawCompare(); drawProfile(); });
}
async function drawCompare() {
  const el = $("#cmp-chart");
  if (!sel.length) return Plotly.purge(el), el.innerHTML = '<p class="empty">Select at least one country.</p>';
  try {
    const d = await api(`/api/compare?countries=${encodeURIComponent(sel.join(","))}&metric=${$("#cmp-metric").value}`);
    plot(el, d.series.map((s, i) => ({x:s.years, y:s.values, name:s.country, line:{color:PALETTE[i % 8], width:2.3}})), {hovermode:"x unified", yaxis:{title:{text:d.unit}, gridcolor:"#14233A"}});
  } catch (e) { fail(el, e); }
}
async function drawProfile() {
  const el = $("#profile"); if (!sel.length) return el.innerHTML = "";
  const name = sel[sel.length - 1];
  try {
    const o = await api(`/api/overview?country=${encodeURIComponent(name)}`);
    el.innerHTML = `<h2 style="margin-top:24px">${esc(o.country)} profile, ${o.year}</h2>` + kpiHTML(o.kpis, o.year) + card("Generation by source", "TWh per year", "pf-stack", 320);
    plot("#pf-stack", stackTraces(o.timeseries), {hovermode:"x unified"});
  } catch (e) { fail(el, e); }
}

/* ---------- Forecast ---------- */
function initForecast() {
  fillCountrySelect($("#fc-country")); $("#fc-country").value = "World";
  $("#fc-target").innerHTML = Object.entries(META.targets).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  $("#fc-h").oninput = e => $("#fc-h-label").textContent = `${e.target.value} years`;
  $("#fc-run").onclick = runForecast;
}
async function runForecast() {
  const out = $("#fc-out"), btn = $("#fc-run"); btn.disabled = true; skeleton(out);
  const q = `country=${encodeURIComponent($("#fc-country").value)}&target=${$("#fc-target").value}&horizon=${$("#fc-h").value}`;
  try {
    const r = await api(`/api/forecast?${q}`), f = r.forecast, b = r.backtest, m = r.metrics[0];
    out.innerHTML = `<div class="pills"><div class="pill">Best model on holdout<b>${esc(r.best_label)}</b></div><div class="pill">MAPE<b>${fmt(m.mape, 2)}%</b></div><div class="pill">RMSE<b>${fmt(m.rmse, 1)} TWh</b></div><div class="pill">Last observed year<b>${r.history.years.at(-1)}</b></div></div>
    ${card(`${esc(r.country)}: ${esc(r.label.toLowerCase())}, history and forecast`, "TWh per year. Shaded band is an indicative range from backtest error, not a calibrated interval.", "fc-main", 420)}
    <div class="grid2"><div class="card"><h3>Model comparison</h3><p class="sub">Trained through ${b.train_end}, scored on ${b.holdout_years[0]}–${b.holdout_years.at(-1)}. Sorted by RMSE.</p><div class="tbl"><table><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>MAPE</th></tr>${r.metrics.map(x => `<tr class="${x.model === r.best_model ? "best" : ""}"><td>${esc(x.label)}</td><td>${fmt(x.mae, 1)}</td><td>${fmt(x.rmse, 1)}</td><td>${fmt(x.mape, 2)}%</td></tr>`).join("")}</table></div></div>
    ${card("Backtest: predictions versus actuals", "Models never saw these years during training", "fc-bt", 300)}</div>
    <div class="card"><a class="btn" href="/api/forecast/export.csv?${q}" download>Download forecast CSV</a><ul class="notes">${r.method_notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></div>`;
    const h = r.history, last = h.years.at(-1);
    const others = Object.entries(f.models).filter(([k]) => k !== r.best_model).map(([k, v]) => ({x:[last, ...f.years], y:[h.values.at(-1), ...v], name:META.models[k], line:{color:"#5B6B82", width:1, dash:"dot"}, hoverinfo:"skip", legendgroup:"others", visible:"legendonly"}));
    plot("#fc-main", [{x:h.years, y:h.values, name:"History", line:{color:"#2DD4F0", width:2.5}},
      {x:[last, ...f.years, ...[last, ...f.years].reverse()], y:[h.values.at(-1), ...f.upper, ...[h.values.at(-1), ...f.lower].reverse()], fill:"toself", fillcolor:"rgba(61,220,151,.14)", line:{width:0}, name:"Indicative range", hoverinfo:"skip"},
      {x:[last, ...f.years], y:[h.values.at(-1), ...f.best], name:`Forecast: ${r.best_label}`, line:{color:"#3DDC97", width:2.8}}, ...others],
      {hovermode:"x unified", shapes:[{type:"line", x0:last, x1:last, yref:"paper", y0:0, y1:1, line:{color:"#2b4466", dash:"dash", width:1}}]});
    const ents = Object.entries(b.predictions);
    plot("#fc-bt", [{x:b.holdout_years, y:b.actual, name:"Actual", mode:"lines+markers", line:{color:"#E9EFF8", width:2.5}},
      ...ents.map(([k, v], i) => ({x:b.holdout_years, y:v, name:META.models[k], line:{color:k === r.best_model ? "#3DDC97" : PALETTE[(i + 3) % 8], width:k === r.best_model ? 2.6 : 1.2, dash:k === r.best_model ? "solid" : "dot"}}))], {hovermode:"x unified", legend:{orientation:"h", y:-0.3, font:{size:10}}});
  } catch (e) { fail(out, e); } finally { btn.disabled = false; }
}

/* ---------- Data upload ---------- */
let UP = null, UPROWS = [], filters = [];
function initData() {
  const drop = $("#drop"), file = $("#file");
  drop.onclick = e => { if (e.target !== file) file.click(); };
  drop.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } };
  ["dragover", "dragenter"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => e.dataTransfer.files[0] && upload(e.dataTransfer.files[0]));
  file.onchange = () => file.files[0] && upload(file.files[0]);
}
async function upload(f) {
  const err = $("#up-error"); err.hidden = true;
  if (f.size > 10 * 1024 * 1024) { err.textContent = "File exceeds the 10 MB limit."; err.hidden = false; return; }
  skeleton($("#up-out"));
  const fd = new FormData(); fd.append("file", f);
  try { UP = await api("/api/upload", {method:"POST", body:fd}); filters = []; renderUpload(); await runQuery(); }
  catch (e) { $("#up-out").innerHTML = ""; err.textContent = e.message; err.hidden = false; }
}
function renderUpload() {
  const r = UP.report, cols = UP.columns, num = cols.filter(c => c.kind === "numeric").map(c => c.name), all = cols.map(c => c.name);
  const o = a => a.map(n => `<option>${esc(n)}</option>`).join("");
  $("#up-out").innerHTML = `<div class="card"><h3>${esc(UP.filename)}: ${fmt(r.rows, 0)} rows, ${r.cols} columns</h3>
    <ul class="notes">${r.actions.length ? r.actions.map(a => `<li>${esc(a)}</li>`).join("") : "<li>The file was already clean. No changes were needed.</li>"}${r.warnings.map(w => `<li style="color:var(--amber)">${esc(w)}</li>`).join("")}</ul>
    <div class="tbl"><table><tr><th>Column</th><th>Type</th><th>Missing</th><th>Unique</th><th>Min</th><th>Mean</th><th>Max</th></tr>${cols.map(c => `<tr><td>${esc(c.name)}</td><td>${c.kind}</td><td>${c.missing}</td><td>${c.unique}</td><td>${c.kind === "numeric" ? fmt(c.min, 2) : esc(c.min ?? "")}</td><td>${c.kind === "numeric" ? fmt(c.mean, 2) : ""}</td><td>${c.kind === "numeric" ? fmt(c.max, 2) : esc(c.max ?? "")}</td></tr>`).join("")}</table></div></div>
  <div class="card"><h3>Filter</h3><div class="controls"><label class="field">Column <select id="f-col">${o(all)}</select></label>
    <label class="field">Condition <select id="f-op"><option value="eq">equals</option><option value="ne">not equal</option><option value="gt">greater than</option><option value="gte">at least</option><option value="lt">less than</option><option value="lte">at most</option><option value="contains">contains</option></select></label>
    <label class="field">Value <input type="text" id="f-val"></label><button class="btn" id="f-add">Add filter</button></div><div id="f-chips" class="chips"></div><p id="f-count" class="sub"></p></div>
  <div class="card"><h3>Chart</h3><div class="controls"><label class="field">Type <select id="c-type"><option value="line">Line</option><option value="bar">Bar</option><option value="scatter">Scatter</option><option value="histogram">Histogram</option></select></label>
    <label class="field">X <select id="c-x">${o(all)}</select></label><label class="field">Y <select id="c-y">${o(num.length ? num : all)}</select></label>
    <label class="field">Split by <select id="c-g"><option value="">None</option>${o(cols.filter(c => c.kind === "text" && c.unique <= 12).map(c => c.name))}</select></label>
    <button class="btn primary" id="c-exp">Export filtered CSV</button></div><div id="u-chart" class="chart" style="height:380px"></div></div>`;
  if (num.length) $("#c-y").value = num[0];
  const x0 = cols.find(c => c.kind === "date") || cols.find(c => /year/i.test(c.name)); if (x0) $("#c-x").value = x0.name;
  $("#f-add").onclick = () => { const v = $("#f-val").value.trim(); if (!v) return toast("Enter a value to filter on"); filters.push({col:$("#f-col").value, op:$("#f-op").value, value:v}); $("#f-val").value = ""; runQuery(); };
  ["c-type", "c-x", "c-y", "c-g"].forEach(id => $("#" + id).onchange = drawUser);
  $("#c-exp").onclick = exportCsv;
}
async function runQuery() {
  try {
    const d = await api(`/api/upload/${UP.id}/query`, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({filters, limit:5000})});
    UPROWS = d.rows;
    $("#f-count").textContent = `${fmt(d.matched_rows, 0)} of ${fmt(d.total_rows, 0)} rows match${d.matched_rows > 5000 ? " (chart shows the first 5,000)" : ""}.`;
    $("#f-chips").innerHTML = filters.map((f, i) => `<span class="chip">${esc(f.col)} ${esc(f.op)} ${esc(f.value)}<button data-i="${i}" aria-label="Remove filter">×</button></span>`).join("");
    $$("#f-chips button").forEach(b => b.onclick = () => { filters.splice(+b.dataset.i, 1); runQuery(); });
    drawUser();
  } catch (e) { filters.pop(); toast(e.message); runQuery().catch(() => {}); }
}
function drawUser() {
  const el = $("#u-chart"), t = $("#c-type").value, x = $("#c-x").value, y = $("#c-y").value, g = $("#c-g").value;
  if (!UPROWS.length) return Plotly.purge(el), el.innerHTML = '<p class="empty">No rows match the current filters.</p>';
  const groups = {}; UPROWS.forEach(r => (groups[g ? r[g] ?? "(blank)" : "All"] ||= []).push(r));
  const traces = Object.entries(groups).map(([k, rows], i) => {
    const c = PALETTE[i % 8];
    if (t === "histogram") return {type:"histogram", x:rows.map(r => r[y]), name:k, marker:{color:c}, opacity:.8};
    if (t === "bar") return {type:"bar", x:rows.map(r => r[x]), y:rows.map(r => r[y]), name:k, marker:{color:c}};
    const sorted = t === "line" ? rows.slice().sort((a, b) => a[x] > b[x] ? 1 : -1) : rows;
    return {type:"scatter", mode:t === "line" ? "lines" : "markers", x:sorted.map(r => r[x]), y:sorted.map(r => r[y]), name:k, line:{color:c, width:2}, marker:{color:c, size:6}};
  });
  plot(el, traces, {hovermode:t === "scatter" ? "closest" : "x unified", barmode:"group", xaxis:{title:{text:t === "histogram" ? y : x}, gridcolor:"#14233A"}, yaxis:{title:{text:t === "histogram" ? "count" : y}, gridcolor:"#14233A"}, showlegend:Object.keys(groups).length > 1});
}
async function exportCsv() {
  try {
    const r = await fetch(`/api/upload/${UP.id}/export`, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({filters, limit:5000})});
    if (!r.ok) throw new Error("Export failed");
    const a = Object.assign(document.createElement("a"), {href:URL.createObjectURL(await r.blob()), download:"gridsense_export.csv"}); a.click(); URL.revokeObjectURL(a.href);
  } catch (e) { toast(e.message); }
}

/* ---------- Boot ---------- */
(async function boot() {
  try {
    [META, COUNTRIES] = await Promise.all([api("/api/meta"), api("/api/countries")]);
    $("#sample-banner").hidden = !META.is_sample;
  } catch (e) { document.body.insertAdjacentHTML("afterbegin", `<div class="error" style="margin:20px">GridSense could not reach its API: ${esc(e.message)}</div>`); return; }
  route();
})();
