"use strict";

const Core = window.RA9Core;

const state = {
  mode: "playback",
  category: "replay",
  index: [],
  summary: null,
  provenance: null,
  reference: null,
  run: null,
  tick: 0,
  playing: false,
  speed: 1,
  raf: null,
  last: 0,
  results: null,
  comparePair: "M02-M04",
  compareTick: 0,
  comparePlaying: false,
  compareRaf: null,
  compareLast: 0,
  compareData: null,
  demoStep: 0,
};

const CATEGORY_LABEL = { replay: "Replay · I4", ecu: "ECU disabling · A1", sybil: "Sybil exhaustion · A2" };
const CONDITION_LABEL = {
  M01: "M01 · legitimate baseline", M02: "M02 · replay + temporal IDS",
  M03: "M03 · replay + authentication", M04: "M04 · replay + risk mitigation",
  M05: "M05 · authentication + risk", M06: "M06 · legitimate + risk",
  E01: "E01 · legitimate baseline", E02: "E02 · replay (no defense)",
  E03: "E03 · replay + temporal IDS", E04: "E04 · replay + authentication",
  E05: "E05 · legitimate + authentication", E06: "E06 · legitimate baseline",
  E07: "E07 · A1 without specific defense", E08: "E08 · A1 + temporal IDS",
  E09: "E09 · A1 + access control", E10: "E10 · authorized maintenance",
  E11: "E11 · authenticated, not authorized", E12: "E12 · legitimate baseline",
  E13: "E13 · A2 without specific defense", E14: "E14 · A2 + temporal IDS",
  E15: "E15 · A2 + session management", E16: "E16 · legitimate + defense",
  E17: "E17 · high legitimate demand",
};

const FEATURE_FALLBACK = {
  M02: { ids: true }, M03: { authentication: true }, M04: { mitigation: true },
  M05: { authentication: true, mitigation: true }, M06: { mitigation: true },
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

function fmt(value, digits = 2, unit = "") {
  if (value === null || value === undefined || Number.isNaN(value)) return "n/a";
  return `${Number(value).toFixed(digits)}${unit}`;
}
function pct(value, digits = 1) {
  if (value === null || value === undefined) return "n/a";
  return `${(100 * Number(value)).toFixed(digits)}%`;
}
function clamp(value, low, high) { return Math.max(low, Math.min(high, value)); }
function escapeText(text) {
  return String(text).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}
function surface(element, fallbackWidth = 760, fallbackHeight = 320, minHeight = 120) {
  return {
    w: Math.max(320, element.clientWidth || fallbackWidth),
    h: Math.max(minHeight, element.clientHeight || fallbackHeight),
  };
}
function svgFrame(width, height, inner) {
  return `<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" preserveAspectRatio="xMidYMid meet" role="img">${inner}</svg>`;
}
function polyline(points, color, width, dash = "", opacity = 1) {
  if (!points.length) return "";
  return `<polyline points="${points.map((point) => `${point[0].toFixed(2)},${point[1].toFixed(2)}`).join(" ")}" fill="none" stroke="${color}" stroke-width="${width}" ${dash ? `stroke-dasharray="${dash}"` : ""} opacity="${opacity}" stroke-linejoin="round" stroke-linecap="round"/>`;
}
function latest(items, moment, predicate = () => true) {
  let found = null;
  for (const item of items || []) {
    if (!predicate(item)) continue;
    if (item.time === null || item.time === undefined) continue;
    if (item.time <= moment + 1e-6) found = item;
  }
  return found;
}
function tickFromTime(run, time) {
  if (time === null || time === undefined) return null;
  let best = 0;
  let distance = Infinity;
  run.timeline.forEach((value, index) => {
    const delta = Math.abs(value - time);
    if (delta < distance) { distance = delta; best = index; }
  });
  return best;
}
function feature(run, name) {
  const features = run.meta.features || {};
  if (features[name] !== undefined) return features[name];
  const fallback = FEATURE_FALLBACK[run.meta.condition] || {};
  return fallback[name];
}
function featureText(value) {
  if (value === undefined || value === null) return "not recorded";
  return value ? "enabled" : "not enabled";
}

async function fetchJSON(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response.json();
}

async function init() {
  try {
    const [index, reference] = await Promise.all([fetchJSON("/api/index"), fetchJSON("/api/reference")]);
    state.index = index.runs;
    state.summary = index.summary;
    state.reference = reference;
    try { state.provenance = await fetchJSON("/api/provenance"); } catch (error) { state.provenance = null; }
    bindControls();
    populateConditions();
    await selectDefaultRun();
    await applyDeepLink();
    window.addEventListener("resize", () => {
      if (state.mode === "playback") renderFrame();
      if (state.mode === "compare") renderCompareBody();
      if (state.mode === "results") renderResults();
    });
  } catch (error) {
    document.body.innerHTML = `<div style="padding:40px;font-family:sans-serif"><h2>Demonstrator could not load data</h2><p>${escapeText(error.message)}</p><p class="small">Start with --results pointing at the phase 8 results directory. CARLA and vcan0 are not required.</p></div>`;
  }
}

function bindControls() {
  $$("#categories button").forEach((button) => {
    button.addEventListener("click", async () => {
      $$("#categories button").forEach((item) => item.classList.remove("active"));
      button.classList.add("active");
      state.category = button.dataset.category;
      state.run = null;
      populateConditions();
      await selectDefaultRun();
    });
  });
  $("#modeTabs").addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    setMode(button.dataset.mode);
  });
  $("#conditionSelect").addEventListener("change", async () => {
    populateRuns();
    await loadSelectedRun();
  });
  $("#runSelect").addEventListener("change", loadSelectedRun);
  $("#includeSmoke").addEventListener("change", async () => {
    populateRuns();
    await loadSelectedRun();
  });
  $("#play").addEventListener("click", togglePlay);
  $("#restart").addEventListener("click", () => { pause(); seek(0); });
  $("#prev").addEventListener("click", () => seek(state.tick - 1));
  $("#next").addEventListener("click", () => seek(state.tick + 1));
  $("#seek").addEventListener("input", (event) => seek(Number(event.target.value)));
  $$("#speedGroup button").forEach((button) => {
    button.addEventListener("click", () => {
      state.speed = Number(button.dataset.speed);
      $$("#speedGroup button").forEach((item) => item.classList.toggle("active", item === button));
    });
  });
  document.addEventListener("keydown", (event) => {
    if (event.target.tagName === "SELECT" || event.target.tagName === "INPUT") return;
    if (event.code === "Space") { event.preventDefault(); if (state.mode === "playback") togglePlay(); }
    if (event.code === "ArrowRight") { event.preventDefault(); if (state.mode === "playback") seek(state.tick + 1); }
    if (event.code === "ArrowLeft") { event.preventDefault(); if (state.mode === "playback") seek(state.tick - 1); }
    if (event.code === "Home") { event.preventDefault(); if (state.mode === "playback") { pause(); seek(0); } }
  });
  $("#demoButton").addEventListener("click", startDemo);
  $("#demoClose").addEventListener("click", closeDemo);
  $("#demoPrev").addEventListener("click", () => showDemoStep(state.demoStep - 1));
  $("#demoNext").addEventListener("click", () => showDemoStep(state.demoStep + 1));
}

function setMode(mode) {
  if (state.mode === "playback" && mode !== "playback") pause();
  if (state.mode === "compare" && mode !== "compare") stopComparePlayback();
  state.mode = mode;
  $("#app").className = `app mode-${mode}`;
  $$("#modeTabs button").forEach((button) => button.classList.toggle("active", button.dataset.mode === mode));
  const playback = mode === "playback";
  const compare = mode === "compare";
  const results = mode === "results";
  ["viewPanel", "signalsPanel", "timelinePanel", "riskPanel", "responsePanel", "defensePanel", "selectorPanel"]
    .forEach((id) => $(`#${id}`).classList.toggle("hidden", !playback));
  $("#comparePanel").classList.toggle("hidden", !compare);
  $("#resultsPanel").classList.toggle("hidden", !results);
  $("#resultsSide").classList.toggle("hidden", !results);
  $("#rightPanel").classList.toggle("hidden", !playback && !results);
  $("#transport").classList.toggle("hidden", !playback);
  if (compare) renderCompare();
  if (results) renderResults();
  if (playback && state.run) renderFrame();
}

function runsForCategory() {
  return state.index.filter((run) => run.category === state.category && run.playable !== false);
}

function populateConditions() {
  const runs = runsForCategory();
  const conditions = [...new Set(runs.map((run) => run.condition))];
  const order = { M01: 0, M02: 1, M03: 2, M04: 3, M05: 4, M06: 5, E01: 0, E02: 1, E03: 2, E04: 3, E05: 4, E06: 0, E07: 1, E08: 2, E09: 3, E10: 4, E11: 5, E12: 0, E13: 1, E14: 2, E15: 3, E16: 4, E17: 5 };
  conditions.sort((a, b) => (a[0] === b[0] ? (order[a] || 0) - (order[b] || 0) : a.localeCompare(b)));
  const select = $("#conditionSelect");
  select.innerHTML = conditions.map((condition) => `<option value="${condition}">${escapeText(CONDITION_LABEL[condition] || condition)}</option>`).join("");
  const preferred = state.category === "replay" ? "M02" : state.category === "ecu" ? "E07" : "E13";
  select.value = conditions.includes(preferred) ? preferred : conditions[0];
  populateRuns();
}

function populateRuns() {
  const condition = $("#conditionSelect").value;
  const includeAll = $("#includeSmoke").checked;
  let runs = runsForCategory().filter((run) => run.condition === condition);
  if (!includeAll) runs = runs.filter((run) => run.run_type === "official");
  runs.sort((a, b) => {
    const typeOrder = { official: 0, exploratory: 1, smoke: 2 };
    if (typeOrder[a.run_type] !== typeOrder[b.run_type]) return typeOrder[a.run_type] - typeOrder[b.run_type];
    return (a.block || a.repetition || 0) - (b.block || b.repetition || 0);
  });
  const select = $("#runSelect");
  select.innerHTML = runs.length
    ? runs.map((run) => {
        const block = run.block ? `block ${run.block}` : `r${run.repetition}`;
        return `<option value="${run.run_id}">${block} · ${run.run_type} · ${run.run_id.slice(-8)}</option>`;
      }).join("")
    : `<option value="">no runs</option>`;
}

async function selectDefaultRun() {
  populateRuns();
  await loadSelectedRun();
}

async function loadSelectedRun() {
  const runId = $("#runSelect").value;
  if (!runId) {
    state.run = null;
    return;
  }
  state.run = await fetchJSON(`/api/run/${encodeURIComponent(runId)}`);
  state.tick = 0;
  if (!state.run.timeline.length) {
    $("#trajectoryWrap").innerHTML = `<p class="small" style="padding:20px">This preserved artifact has no vehicle_state records and cannot be replayed. It remains available on disk for provenance. Select another run.</p>`;
    $("#viewTitle").textContent = "Artifact not playable";
    $("#viewTag").textContent = "preserved smoke";
    return;
  }
  renderMeta();
  renderFrame();
}

function renderMeta() {
  if (!state.run) return;
  const meta = state.run.meta;
  $("#datasetBadge").textContent = `${meta.run_type} dataset`;
  const lines = [
    `<b>${escapeText(meta.condition)}</b> · ${escapeText(meta.scenario)} · ${escapeText(meta.phase)}`,
    `Run type: <b>${escapeText(meta.run_type)}</b> · ${escapeText(meta.dataset_source || "")}`,
    `Frames: ${state.run.timeline.length} · duration ${fmt(state.run.timeline[state.run.timeline.length - 1], 2, " s")}`,
  ];
  if (meta.max_lateral_deviation_m !== undefined) lines.push(`Max lateral deviation: <b>${fmt(meta.max_lateral_deviation_m, 2, " m")}</b>`);
  if (meta.summary && meta.summary.final_yaw_degree !== undefined) lines.push(`Final yaw: ${fmt(meta.summary.final_yaw_degree, 2, "°")}`);
  $("#runMeta").innerHTML = lines.join("<br>");
  $("#provenanceBody").innerHTML = [
    `Run ID: <code>${escapeText(meta.run_id)}</code>`,
    `Phase: ${escapeText(meta.phase)} · scenario ${escapeText(meta.scenario)} · ${escapeText(meta.run_type)}`,
    meta.block !== null && meta.block !== undefined ? `Block: ${meta.block}` : `Repetition: ${meta.repetition}`,
    `Code head: <code>${escapeText((meta.code_head || "n/a").slice(0, 8))}</code>`,
    `Manifest SHA-256: <code>${escapeText(meta.manifest_sha256.slice(0, 16))}…</code>`,
    `Summary SHA-256: <code>${escapeText(meta.summary_sha256.slice(0, 16))}…</code>`,
    `Config SHA-256: <code>${escapeText((meta.config_sha256 || "n/a").slice(0, 16))}…</code>`,
    `<span class="small">Read-only recorded artifacts; no live simulation and no log modification.</span>`,
  ].join("<br>");
}

function currentTime() {
  if (!state.run || !state.run.timeline.length) return 0;
  return Core.timeAt(state.run.timeline, Math.round(state.tick));
}

function seek(tick) {
  if (!state.run) return;
  state.tick = Core.clampTick(state.run.timeline.length, tick);
  renderFrame();
}

function pause() {
  state.playing = false;
  $("#play").textContent = "▶";
  if (state.raf) { cancelAnimationFrame(state.raf); state.raf = null; }
}

function togglePlay() {
  if (!state.run) return;
  if (state.playing) { pause(); return; }
  if (Math.round(state.tick) >= state.run.timeline.length - 1) state.tick = 0;
  state.playing = true;
  $("#play").textContent = "⏸";
  state.last = performance.now();
  state.raf = requestAnimationFrame(stepPlayback);
}

function stepPlayback(now) {
  if (!state.playing || !state.run) return;
  const elapsed = Math.max(0, (now - state.last) / 1000);
  state.last = now;
  const clock = { tick: Math.round(state.tick), playing: true, speed: state.speed, length: state.run.timeline.length };
  const next = Core.advance(clock, elapsed);
  state.tick = next.tick;
  if (!next.playing) { pause(); renderFrame(); return; }
  renderFrame();
  state.raf = requestAnimationFrame(stepPlayback);
}

function frameIndex() {
  return Core.clampTick(state.run ? state.run.timeline.length : 0, Math.round(state.tick));
}

function renderFrame() {
  if (!state.run) return;
  const index = frameIndex();
  $("#seek").max = String(state.run.timeline.length - 1);
  $("#seek").value = String(index);
  $("#timeLabel").textContent = fmt(state.run.timeline[index], 2, " s");
  $("#frameLabel").textContent = `tick ${index} · frame ${state.run.frames[index]}`;
  if (state.run.meta.category === "replay") renderTrajectory(index);
  if (state.run.meta.category === "ecu") renderEcuView(index);
  if (state.run.meta.category === "sybil") renderSessionView(index);
  renderSignals(index);
  renderTimeline(index);
  renderRisk(index);
  renderResponse(index);
  renderDefense(index);
}

function projectFactory(xs, ys, width, height, pad) {
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const spanX = Math.max(maxX - minX, 1e-6), spanY = Math.max(maxY - minY, 1e-6);
  const scale = Math.min((width - 2 * pad) / spanX, (height - 2 * pad) / spanY);
  const offsetX = pad + ((width - 2 * pad) - spanX * scale) / 2;
  const offsetY = pad + ((height - 2 * pad) - spanY * scale) / 2;
  const project = (x, y) => [offsetX + (x - minX) * scale, height - (offsetY + (y - minY) * scale)];
  return { project, minX, maxX, minY, maxY, scale };
}

function renderTrajectory(index) {
  const run = state.run;
  const element = $("#trajectoryWrap");
  const { w, h } = surface(element, 760, 400);
  const pad = 38;
  const reference = run.meta.category === "replay" ? state.reference : null;
  const xs = [...run.vehicle.x, ...(reference ? reference.x : [])];
  const ys = [...run.vehicle.y, ...(reference ? reference.y : [])];
  const geometry = projectFactory(xs, ys, w, h, pad);
  const observed = run.vehicle.x.map((x, i) => geometry.project(x, run.vehicle.y[i]));
  const trail = observed.slice(0, index + 1);
  const refPoints = reference ? reference.x.map((x, i) => geometry.project(x, reference.y[i])) : [];
  const current = geometry.project(run.vehicle.x[index], run.vehicle.y[index]);
  const yaw = (run.vehicle.yaw[index] || 0) * Math.PI / 180;
  const heading = [current[0] + 13 * Math.sin(yaw), current[1] - 13 * Math.cos(yaw)];
  let deviation = null;
  if (reference && reference.x.length > index) {
    deviation = Math.hypot(run.vehicle.x[index] - reference.x[index], run.vehicle.y[index] - reference.y[index]);
  }
  const t = run.timeline[index];
  const replayActive = run.replay_window.length === 2 && t >= run.replay_window[0] - 1e-6 && t <= run.replay_window[1] + 1e-6;
  const attacking = ["M02", "M04", "E02", "E03"].includes(run.meta.condition);
  const egoColor = replayActive && attacking ? "#c0392b" : "#1f4e79";
  let grid = "";
  const span = Math.max(geometry.maxX - geometry.minX, geometry.maxY - geometry.minY);
  const step = span > 120 ? 50 : span > 40 ? 20 : 10;
  for (let value = Math.ceil(geometry.minX / step) * step; value <= geometry.maxX; value += step) {
    const [x] = geometry.project(value, geometry.minY);
    grid += `<line x1="${x}" y1="${pad}" x2="${x}" y2="${h - pad}" stroke="#eef3f7" stroke-width="1"/>`;
  }
  for (let value = Math.ceil(geometry.minY / step) * step; value <= geometry.maxY; value += step) {
    const [, y] = geometry.project(geometry.minX, value);
    grid += `<line x1="${pad}" y1="${y}" x2="${w - pad}" y2="${y}" stroke="#eef3f7" stroke-width="1"/>`;
  }
  const start = observed[0], end = observed[observed.length - 1];
  const inner = [
    `<rect x="0" y="0" width="${w}" height="${h}" fill="#fbfdff"/>`,
    grid,
    refPoints.length ? polyline(refPoints, "#aed6f1", 2, "6 4", 0.95) : "",
    polyline(observed, "#2e86c1", 1.2, "", 0.22),
    polyline(trail, egoColor, 2.6),
    `<circle cx="${start[0]}" cy="${start[1]}" r="3.5" fill="#5d6d7e"/>`,
    `<circle cx="${end[0]}" cy="${end[1]}" r="3.5" fill="#aed6f1"/>`,
    `<circle cx="${current[0]}" cy="${current[1]}" r="7" fill="${egoColor}" stroke="#fff" stroke-width="2"/>`,
    `<line x1="${current[0]}" y1="${current[1]}" x2="${heading[0]}" y2="${heading[1]}" stroke="${egoColor}" stroke-width="2"/>`,
    `<text x="12" y="20" font-size="11" fill="#5d6d7e">CARLA x / y (m) · ${reference ? "reference = mean of 10 official M01 runs" : "recorded trajectory"}</text>`,
    `<text x="12" y="${h - 12}" font-size="11" fill="#5d6d7e">Current deviation: ${deviation === null ? "n/a" : `${deviation.toFixed(2)} m`} · speed ${fmt(run.vehicle.speed[index], 2, " m/s")} · ${run.replay_events ? `${run.replay_events} replay events` : "no replay events"}</text>`,
    replayActive ? `<text x="${w - 12}" y="20" text-anchor="end" font-size="11" fill="#c0392b">replay window active</text>` : "",
    `<g transform="translate(${pad},${h - pad - 26})"><line x1="0" y1="0" x2="${10 * geometry.scale}" y2="0" stroke="#5d6d7e" stroke-width="2"/><text x="0" y="-5" font-size="9" fill="#5d6d7e">10 m</text></g>`,
  ].join("");
  element.innerHTML = svgFrame(w, h, inner);
  $("#viewTitle").textContent = "Vehicle trajectory and reference";
  $("#viewTag").textContent = "Trajectory reconstruction · no RGB frames recorded";
}

function renderEcuView(index) {
  const run = state.run;
  const element = $("#trajectoryWrap");
  const ecu = run.ecu;
  const current = ecu.state[index] || "OPERATIONAL";
  const moment = run.timeline[index];
  const states = ["OPERATIONAL", "MAINTENANCE", "UNAVAILABLE", "RECOVERING"];
  const descriptions = {
    OPERATIONAL: "Assistance available. Normal synthetic service state.",
    MAINTENANCE: "Authorized maintenance window; assistance temporarily unavailable.",
    UNAVAILABLE: "Assistance unavailable. Requested without authorization in this run.",
    RECOVERING: "Recovery timer active; assistance returns when complete.",
  };
  const decision = latest(ecu.decisions, moment);
  const request = latest(ecu.requests, moment);
  const transition = latest(ecu.transitions, moment);
  const destination = ecu.transitions.find((item) => item.time !== null && item.time > moment + 1e-6 && item.previous === current);
  const recovery = destination ? `${(destination.time - moment).toFixed(2)} s to ${destination.current}` : "no pending transition";
  let html = `<div class="scenario-wrap">
    <div class="scenario-head">
      <div><h3>Synthetic ECU — Shadow Mode</h3><p class="small">A1 functionality-disabling scenario. State is recorded, not commanded by this interface.</p></div>
      <span class="shadow-label">Synthetic ECU — Shadow Mode</span>
    </div>
    <div class="ecu-large">`;
  states.forEach((name) => {
    const css = name === "UNAVAILABLE" ? "unavailable" : name === "RECOVERING" ? "recovering" : "";
    const first = ecu.state.findIndex((value) => value === name);
    html += `<button class="ecu-box ${css} ${current === name ? "active" : ""}" data-jump="${first}" title="Jump to the first recorded tick in ${name}">
      <b>${name}</b><small>${descriptions[name]}${first >= 0 ? `<br>first at ${fmt(run.timeline[first], 2)} s` : ""}</small></button>`;
  });
  html += `</div><div class="transition-log">`;
  const events = [
    `<div><b>Current:</b> ${current} · ${fmt(ecu.state_seconds[index], 2)} s in state</div>`,
    `<div><b>Assistance:</b> ${ecu.assist_available[index] ? "available" : "unavailable"} · demand ${ecu.demand[index] ? "on" : "off"}</div>`,
    `<div><b>Request:</b> ${request ? `credential ${escapeText(request.credential || "unknown")} at ${fmt(request.time, 2)} s` : "none recorded"}</div>`,
    `<div><b>Authentication:</b> ${decision ? (decision.authenticated === null || decision.authenticated === undefined ? "not established" : decision.authenticated ? "valid" : "invalid") : "no decision yet"}</div>`,
    `<div><b>Policy decision:</b> ${decision ? `${escapeText(decision.decision)}${decision.reason ? ` · ${escapeText(decision.reason)}` : ""}` : "no decision yet"}</div>`,
    `<div><b>Recovery:</b> ${recovery}</div>`,
    `<div><b>Last transition:</b> ${transition ? `${fmt(transition.time, 2)} s · ${transition.previous} → ${transition.current}` : "none recorded"}</div>`,
    `<div><b>Mismatch:</b> ${ecu.mismatch[index] ? "demand/availability mismatch" : "none"}</div>`,
    `<div style="grid-column:1/3"><b>Status:</b> No braking loss, trajectory change or physical consequence is simulated. ${run.meta.condition === "E09" ? "Access control rejected the unauthenticated request; the ECU remained operational." : run.meta.condition === "E10" ? "This is the authorized maintenance reference, not an attack." : "The recorded state transitions are shown without post-processing."}</div>`,
  ];
  events.forEach((item) => { html += item; });
  html += `</div></div>`;
  element.innerHTML = html;
  $$("[data-jump]", element).forEach((button) => {
    button.addEventListener("click", () => {
      const target = Number(button.dataset.jump);
      if (target >= 0) { pause(); seek(target); }
    });
  });
  $("#viewTitle").textContent = "Synthetic ECU state machine";
  $("#viewTag").textContent = "recorded state · shadow mode";
}

function renderSessionView(index) {
  const run = state.run;
  const element = $("#trajectoryWrap");
  const sessions = run.sessions;
  const capacity = sessions.capacity || 6;
  const active = sessions.active_sessions[index] || [];
  const occupied = sessions.occupied[index] || 0;
  const moment = run.timeline[index];
  const recent = (sessions.decisions || []).filter((item) => item.time !== null && item.time !== undefined && item.time <= moment + 1e-6 && item.decision !== "pending").slice(-8);
  const decision = recent.length ? recent[recent.length - 1] : null;
  const counts = { auth: 0, quota: 0, capacity: 0, admitted: 0, other: 0 };
  (sessions.decisions || []).forEach((item) => {
    if (item.time === null || item.time === undefined || item.time > moment + 1e-6) return;
    const reason = String(item.reason || "");
    if (item.decision === "admitted") counts.admitted += 1;
    else if (reason.includes("authentication") || reason.includes("credential")) counts.auth += 1;
    else if (reason.includes("quota")) counts.quota += 1;
    else if (reason.includes("capacity")) counts.capacity += 1;
    else if (item.decision === "rejected" || item.decision === "expired") counts.other += 1;
  });
  let html = `<div class="scenario-wrap">
    <div class="scenario-head">
      <div><h3>Synthetic Session Manager — Shadow Mode</h3><p class="small">A2 Sybil exhaustion scenario. Six logical resources; occupancy is read from recorded session_state.</p></div>
      <span class="shadow-label">Synthetic Session Manager — Shadow Mode</span>
    </div>
    <div class="session-stat-grid">
      <div class="stat"><b>${occupied}/${capacity}</b><small>active sessions</small></div>
      <div class="stat"><b>${sessions.free[index] ?? "n/a"}</b><small>available slots</small></div>
      <div class="stat"><b>${decision ? escapeText(decision.decision) : "n/a"}</b><small>latest admission</small></div>
      <div class="stat"><b>${sessions.occupancy_rate[index] === null || sessions.occupancy_rate[index] === undefined ? "n/a" : pct(sessions.occupancy_rate[index], 0)}</b><small>occupancy</small></div>
    </div>
    <div class="session-large">`;
  for (let slot = 0; slot < capacity; slot += 1) {
    const session = active[slot];
    const filled = session !== undefined && session !== null;
    const isLegit = run.meta.condition === "E17" || (run.meta.condition === "E16");
    html += `<div class="session-slot ${filled ? "filled" : ""} ${filled && isLegit ? "legit" : ""}">
      <span class="num">slot ${slot + 1}</span>
      <span class="state">${filled ? `session ${escapeText(session)}<br>${isLegit ? "legitimate" : "active"}` : "free"}</span>
    </div>`;
  }
  html += `</div>
    <div class="session-stat-grid">
      <div class="stat"><b>${counts.admitted}</b><small>admissions</small></div>
      <div class="stat"><b>${counts.auth}</b><small>auth rejection events</small></div>
      <div class="stat"><b>${counts.quota + counts.capacity}</b><small>quota / capacity rejections</small></div>
      <div class="stat"><b>${counts.other}</b><small>other rejections</small></div>
    </div>
    <div class="decision-list">`;
  recent.forEach((item) => {
    const reason = String(item.reason || "");
    const css = reason.includes("authentication") || reason.includes("credential") ? "reject-auth" : (reason.includes("quota") || reason.includes("capacity") ? "reject-policy" : "");
    html += `<div>${fmt(item.time, 2)} s · client ${item.client ?? "n/a"} · <b class="${css}">${escapeText(item.decision)}${reason ? ` · ${escapeText(reason)}` : ""}</b></div>`;
  });
  html += `</div>
    <p class="small">${run.meta.condition === "E17" ? "E17 is the legitimate high-demand reference. Capacity saturation and quota rejections are policy outcomes, not evidence of an attack." : "Authentication rejections, quota rejections and capacity rejections are counted separately. Saturation alone is not labelled as an attack."}</p>
  </div>`;
  element.innerHTML = html;
  $("#viewTitle").textContent = "Session resource availability";
  $("#viewTag").textContent = "recorded occupancy · shadow mode";
}

function seriesPoints(values, index, min, max, width, height, pad, total) {
  const points = [];
  const n = Math.max(1, total - 1);
  values.forEach((value, i) => {
    if (value === null || value === undefined || i > index) return;
    const x = pad + (width - 2 * pad) * (i / n);
    const y = height - pad - (height - 2 * pad) * ((value - min) / (max - min));
    points.push([x, y]);
  });
  return points;
}

function renderSignals(index) {
  const run = state.run;
  const element = $("#signalsWrap");
  const { w, h } = surface(element, 760, 190);
  const pad = 34;
  let inner = `<rect x="0" y="0" width="${w}" height="${h}" fill="#fbfdff"/>`;
  let title = "CAN steering signals";
  let tag = "recorded CAN → decoded → applied";
  const total = run.timeline.length;
  const moment = run.timeline[index];
  const grid = (min, max, labels) => {
    let out = "";
    labels.forEach((label) => {
      const y = h - pad - (h - 2 * pad) * ((label - min) / (max - min));
      out += `<line x1="${pad}" y1="${y}" x2="${w - pad}" y2="${y}" stroke="#eef3f7"/><text x="4" y="${y + 3}" font-size="9" fill="#5d6d7e">${label}</text>`;
    });
    return out;
  };
  const band = () => {
    if (run.replay_window.length !== 2) return "";
    const start = tickFromTime(run, run.replay_window[0]);
    const end = tickFromTime(run, run.replay_window[1]);
    const x1 = pad + (w - 2 * pad) * (start / Math.max(1, total - 1));
    const x2 = pad + (w - 2 * pad) * (end / Math.max(1, total - 1));
    return `<rect x="${x1}" y="${pad}" width="${Math.max(2, x2 - x1)}" height="${h - 2 * pad}" fill="#c0392b" opacity="0.08"/>`;
  };
  if (run.meta.category === "replay") {
    const series = [
      { values: run.controls.intended.map((c) => (c && c.steer !== undefined ? c.steer : null)), color: "#aed6f1", dash: "5 4", width: 1.5, label: "intended" },
      { values: run.controls.received.map((c) => (c && c.steer !== undefined ? c.steer : null)), color: "#2e86c1", width: 1.4, label: "received" },
      { values: run.controls.applied.map((c) => (c && c.steer !== undefined ? c.steer : null)), color: "#1f4e79", width: 2.2, label: "applied" },
    ];
    inner += band() + grid(-1, 1, [-1, 0, 1]);
    series.forEach((line) => { inner += polyline(seriesPoints(line.values, index, -1, 1, w, h, pad, total), line.color, line.width, line.dash); });
    const values = [run.controls.intended[index], run.controls.received[index], run.controls.applied[index]].map((c) => (c && c.steer !== undefined ? c.steer : null));
    inner += `<text x="${pad}" y="16" font-size="10" fill="#5d6d7e">steer [-1, 1] · dashed intended · blue received · navy applied · sample ${moment.toFixed(2)} s</text>`;
    inner += `<text x="${w - pad}" y="16" text-anchor="end" font-size="10" fill="#5d6d7e">intended ${fmt(values[0], 3)} · received ${fmt(values[1], 3)} · applied ${fmt(values[2], 3)}</text>`;
    title = "CAN steering signals";
    tag = run.meta.condition === "M03" ? "received → rejected before application" : "recorded CAN / decoded / applied";
  } else if (run.ecu) {
    const available = run.ecu.assist_available.map((value) => (value ? 1 : 0));
    inner += grid(0, 1, [0, 1]);
    inner += polyline(seriesPoints(available, index, 0, 1, w, h, pad, total), "#1f4e79", 2.4);
    inner += `<text x="${pad}" y="16" font-size="10" fill="#5d6d7e">assistance availability (1 = operational, 0 = unavailable)</text>`;
    inner += `<text x="${w - pad}" y="16" text-anchor="end" font-size="10" fill="#5d6d7e">${run.ecu.assist_available[index] ? "available" : "unavailable"} at ${moment.toFixed(2)} s</text>`;
    title = "Functional availability";
    tag = "synthetic ECU · shadow mode";
  } else if (run.sessions) {
    const capacity = run.sessions.capacity || 6;
    const occupied = run.sessions.occupied.map((value) => (value === null ? null : value));
    inner += grid(0, capacity, [0, Math.floor(capacity / 2), capacity]);
    inner += polyline(seriesPoints(occupied, index, 0, capacity, w, h, pad, total), "#1f4e79", 2.4);
    inner += `<text x="${pad}" y="16" font-size="10" fill="#5d6d7e">occupied slots / capacity (${capacity})</text>`;
    inner += `<text x="${w - pad}" y="16" text-anchor="end" font-size="10" fill="#5d6d7e">${run.sessions.occupied[index] ?? "n/a"}/${capacity} at ${moment.toFixed(2)} s</text>`;
    title = "Session resource occupancy";
    tag = "synthetic session manager · shadow mode";
  }
  inner += `<line x1="${pad}" y1="${h - pad}" x2="${w - pad}" y2="${h - pad}" stroke="#cfdbe6"/>`;
  const cursorX = pad + (w - 2 * pad) * (index / Math.max(1, total - 1));
  inner += `<line x1="${cursorX}" y1="${pad}" x2="${cursorX}" y2="${h - pad}" stroke="#e67e22" stroke-width="1.2"/>`;
  element.innerHTML = svgFrame(w, h, inner);
  $("#signalsTitle").textContent = title;
  $("#signalsTag").textContent = tag;
}

function renderTimeline(index) {
  const run = state.run;
  const element = $("#timelineWrap");
  const { w, h } = surface(element, 760, 68, 36);
  const pad = 74;
  const duration = run.timeline[run.timeline.length - 1] || 1;
  const x = (time) => pad + (w - pad - 22) * (time / Math.max(1e-6, duration));
  const top = 10;
  const bottom = h - 14;
  const gap = Math.max(7, (bottom - top) / 4);
  const lanes = { attack: top, detection: top + gap, rejection: top + 2 * gap, mitigation: top + 3 * gap, state: top + 4 * gap };
  const label = (text, y, color = "#5d6d7e") => `<text x="4" y="${y + 3}" font-size="8" fill="${color}">${text}</text>`;
  let inner = `<rect x="0" y="0" width="${w}" height="${h}" fill="#fbfdff"/>`;
  inner += `<line x1="${pad}" y1="${h - 12}" x2="${w - 22}" y2="${h - 12}" stroke="#cfdbe6"/>`;
  const kinds = new Set((run.timeline_events || []).map((item) => item.kind));
  const laneLabel = (kind, text, y, color) => kinds.has(kind) ? label(text, y, color) : "";
  inner += laneLabel("attack", "attack", lanes.attack) + laneLabel("detection", "detection", lanes.detection) + laneLabel("rejection", "rejection", lanes.rejection);
  inner += laneLabel("mitigation", "mitigation", lanes.mitigation, "#a8590d");
  if (kinds.has("state")) inner += label("state", lanes.state);
  else if (kinds.has("session")) inner += label("session", lanes.state);
  const band = (run.timeline_events || []).find((item) => item.kind === "attack");
  if (band) {
    const x1 = x(band.start), x2 = x(band.end);
    inner += `<rect x="${x1}" y="${lanes.attack - 5}" width="${Math.max(2, x2 - x1)}" height="10" fill="#c0392b" opacity="0.18"/>`;
    inner += `<text x="${x1 + 3}" y="${lanes.attack - 8}" font-size="9" fill="#c0392b">replay window (ground truth)</text>`;
  }
  (run.timeline_events || []).forEach((item) => {
    if (item.kind === "attack" || item.time === null || item.time === undefined) return;
    const cx = x(item.time);
    const tooltip = `<title>${escapeText(item.label || item.kind)} · ${fmt(item.time, 2)} s</title>`;
    if (item.kind === "detection") inner += `<circle cx="${cx}" cy="${lanes.detection}" r="3" fill="#c0392b">${tooltip}</circle>`;
    if (item.kind === "rejection") inner += `<text x="${cx}" y="${lanes.rejection + 4}" font-size="11" fill="#7b241c" text-anchor="middle">×${tooltip}</text>`;
    if (item.kind === "mitigation") inner += `<rect x="${cx - 2}" y="${lanes.mitigation - 6}" width="4" height="12" fill="#e67e22">${tooltip}</rect>`;
    if (item.kind === "state" || item.kind === "session") inner += `<rect x="${cx - 2.5}" y="${lanes.state - 5}" width="5" height="10" fill="#2e86c1">${tooltip}</rect>`;
  });
  inner += `<line x1="${x(run.timeline[index])}" y1="4" x2="${x(run.timeline[index])}" y2="${h - 12}" stroke="#1f4e79" stroke-width="1.5"/>`;
  inner += `<text x="${pad}" y="${h - 2}" font-size="9" fill="#5d6d7e">0 s</text><text x="${w - 22}" y="${h - 2}" text-anchor="end" font-size="9" fill="#5d6d7e">${duration.toFixed(1)} s</text>`;
  inner += `<text x="${w - 22}" y="10" text-anchor="end" font-size="9" fill="#1f4e79">current ${run.timeline[index].toFixed(2)} s</text>`;
  element.innerHTML = svgFrame(w, h, inner);
}

function riskValue(run, key, index) {
  if (!run.risk || !run.risk[key]) return null;
  return run.risk[key][index];
}

function renderRisk(index) {
  const run = state.run;
  if (!run.risk) {
    $("#riskBody").innerHTML = `<p class="small">No risk series was recorded for this condition. Recorded series exist for E02/E03/E04 (Phase 6 offline monitor) and M04/M05/M06 (in-run mitigation monitor). The command path and defense panels remain available.</p>`;
    $("#riskBasis").textContent = "not recorded";
    return;
  }
  const items = [
    ["rCAN", "rcan", "CAN anomaly evidence"],
    ["rDEADLINE", "rdeadline", "deadline risk"],
    ["rCURV", "rcurv", "curvature inconsistency"],
    ["rTTC", "rttc", "time-to-collision risk"],
  ];
  let html = `<div class="risk-grid">`;
  items.forEach(([label, key, hint]) => {
    const value = riskValue(run, key, index);
    const width = value === null || value === undefined ? 0 : clamp(value, 0, 1) * 100;
    html += `<div class="risk-row" title="${hint}"><span>${label}</span><div class="bar ${value === null || value === undefined ? "na" : label === "rCAN" ? "red" : ""}"><span style="width:${width}%"></span></div><span>${value === null || value === undefined ? "unavailable" : Number(value).toFixed(2)}</span></div>`;
  });
  html += `</div><div class="index-grid">`;
  [["Cyber", "cyber"], ["Physical", "physical"], ["Integrated", "integrated"]].forEach(([label, key]) => {
    const value = riskValue(run, key, index);
    html += `<div class="index-card"><b>${value === null || value === undefined ? "n/a" : Number(value).toFixed(2)}</b><small>${label}</small></div>`;
  });
  html += `</div>`;
  const coverage = run.risk.coverage ? run.risk.coverage[index] : null;
  let coverageText = "n/a";
  if (coverage && typeof coverage === "object") {
    const available = coverage.available ? Object.entries(coverage.available).filter(([, value]) => value).map(([name]) => name) : [];
    coverageText = `${coverage.count ?? "?"}/${coverage.total ?? 4} available${available.length ? ` · ${available.join(", ")}` : ""}`;
  } else if (coverage !== null && coverage !== undefined) {
    coverageText = `${pct(coverage, 0)}`;
  }
  html += `<p class="note">Coverage ${coverageText} · ${escapeText(run.risk.basis || "recorded")}${run.risk.perspective ? ` · ${escapeText(run.risk.perspective)}` : ""}</p>`;
  if (run.risk.rcan_common_raw) {
    const raw = run.risk.rcan_common_raw[index];
    html += `<p class="note">rCAN raw (including service IDs): ${raw === null || raw === undefined ? "unavailable" : Number(raw).toFixed(2)}</p>`;
  }
  html += `<p class="note">The integrated index is complementary. It does not command mitigation and is not a calibrated probability of attack or collision.</p>`;
  $("#riskBody").innerHTML = html;
  $("#riskBasis").textContent = (run.risk.basis || "recorded").includes("Phase 6") ? "recorded · offline" : "computed";
}

function renderResponse(index) {
  const run = state.run;
  if (!run.response) {
    $("#responseBody").innerHTML = `<p class="small">No mitigation layer in this run. The command path is protocol-only; no shield suggestion or physical intervention is recorded.</p>`;
    $("#shadowTag").textContent = "";
    return;
  }
  const response = run.response.response[index];
  const reason = run.response.reason[index];
  const alphaLat = run.response.alpha_lateral[index];
  const alphaLon = run.response.alpha_longitudinal[index];
  const shadow = run.response.shadow[index];
  const physical = response === "LATERAL_PROTECTION" || response === "LONGITUDINAL_PROTECTION" || response === "FAIL_SAFE";
  const badgeClass = response === "FAIL_SAFE" ? "red" : physical ? "amber" : "";
  let html = `<span class="response-badge ${badgeClass}">${escapeText(response)}</span>`;
  if (shadow) html += ` <span class="tag">shadow suggestion</span>`;
  const ladder = ["NOMINAL", "CYBER_ALERT", "AVAILABILITY_RESPONSE", "LATERAL_PROTECTION", "LONGITUDINAL_PROTECTION", "FAIL_SAFE"];
  html += `<div class="response-ladder">${ladder.map((name) => `<span class="${name === response ? "active" : ""}">${name.replaceAll("_", " ")}</span>`).join("")}</div>`;
  const firstActive = run.response.response.findIndex((value) => value === "LATERAL_PROTECTION");
  const activeTicks = run.response.response.filter((value) => value === "LATERAL_PROTECTION").length;
  html += `<div class="response-line">${firstActive >= 0 ? `First lateral activation: ${fmt(run.timeline[firstActive], 2)} s · active ${activeTicks} ticks` : "No lateral activation recorded in this run"}</div>`;
  html += `<div class="response-line">Reason: ${escapeText(reason || "n/a")}</div>`;
  html += `<div class="response-line">Reference: ${escapeText(run.response.reference_status[index] || "n/a")}</div>`;
  html += `<div class="alpha-row"><span>lateral α</span><div class="bar"><span style="width:${clamp((alphaLat || 0) * 100, 0, 100)}%"></span></div><span>${alphaLat === null ? "n/a" : Number(alphaLat).toFixed(2)}</span></div>`;
  html += `<div class="alpha-row"><span>longit. α</span><div class="bar"><span style="width:${clamp((alphaLon || 0) * 100, 0, 100)}%"></span></div><span>${alphaLon === null ? "n/a" : Number(alphaLon).toFixed(2)}</span></div>`;
  html += `<p class="note">Longitudinal protection is shadow-only in this phase. Lateral authority applies only to the recorded mitigation run.</p>`;
  $("#responseBody").innerHTML = html;
  $("#shadowTag").textContent = shadow ? "shadow suggestion" : "executed";
}

function renderDefense(index) {
  const run = state.run;
  const moment = run.timeline[index];
  if (run.ecu) {
    const transitions = run.ecu.transitions;
    const decisions = run.ecu.decisions;
    const rejections = decisions.filter((item) => String(item.decision || "").toLowerCase() === "rejected").length;
    $("#defenseBody").innerHTML = `<div class="decision"><b>Mode:</b> Synthetic ECU — Shadow Mode</div>
      <div class="decision"><b>Transitions:</b> ${transitions.length} recorded</div>
      <div class="decision"><b>Access decisions:</b> ${decisions.length} · rejected ${rejections}</div>
      <div class="decision"><b>Current availability:</b> ${run.ecu.assist_available[index] ? "available" : "unavailable"}</div>
      <p class="note">Maintenance is authorized separately from unauthorized disablement. No physical consequence is simulated.</p>`;
    $("#defenseTag").textContent = "recorded state";
    return;
  }
  if (run.sessions) {
    const decisions = run.sessions.decisions || [];
    const rejected = decisions.filter((item) => ["rejected", "expired"].includes(item.decision)).length;
    $("#defenseBody").innerHTML = `<div class="decision"><b>Mode:</b> Synthetic Session Manager — Shadow Mode</div>
      <div class="decision"><b>Capacity:</b> ${run.sessions.capacity} logical resources</div>
      <div class="decision"><b>Admission decisions:</b> ${decisions.length} · rejected/expired ${rejected}</div>
      <div class="decision"><b>Current occupancy:</b> ${run.sessions.occupied[index] ?? "n/a"}/${run.sessions.capacity}</div>
      <p class="note">Authentication, quota and capacity rejections are distinct. Saturation alone is not treated as an attack.</p>`;
    $("#defenseTag").textContent = "recorded state";
    return;
  }
  const validation = (run.decisions || []).filter((item) => item.source === "validation_decision");
  const latestValidation = latest(validation, moment);
  const status = latestValidation ? (latestValidation.decision || "n/a") : "no frame yet";
  const mitigation = run.response ? run.response.response[index] : null;
  const replayActive = run.replay_window.length === 2 && moment >= run.replay_window[0] - 1e-6 && moment <= run.replay_window[1] + 1e-6;
  const applied = run.controls.applied[index];
  const received = run.controls.received[index];
  const compare = applied && received && (applied.steer !== received.steer || applied.throttle !== received.throttle || applied.brake !== received.brake);
  let html = `<div class="decision"><b>Temporal IDS:</b> ${featureText(feature(run, "ids"))} · alerts ${run.detections.length}</div>
    <div class="decision"><b>Authentication:</b> ${featureText(feature(run, "authentication"))} · final rejections ${run.rejections.length}</div>
    <div class="decision"><b>Replay window:</b> ${replayActive ? "active" : "inactive"} · ground truth ${run.replay_events} events</div>
    <div class="decision"><b>Latest validation:</b> ${escapeText(status)}${latestValidation && latestValidation.reason ? ` · ${escapeText(latestValidation.reason)}` : ""}</div>
    <div class="pipeline">
      <div class="pipe-node on">CAN received</div><div class="pipe-arrow">→</div><div class="pipe-node ${latestValidation ? "on" : ""}">${latestValidation ? escapeText(latestValidation.decision) : "validation"}</div>
      <div class="pipe-node ${compare ? "on" : ""}">applied steering</div><div class="pipe-arrow">→</div><div class="pipe-node on">vehicle state</div>
    </div>
    <p class="note">${mitigation ? `Mitigation response: <b>${escapeText(mitigation)}</b>. ` : ""}The shield does not block the replay; it only reduces its physical consequences when active. Authority is lateral only; longitudinal protection is shadow-only.</p>`;
  $("#defenseBody").innerHTML = html;
  $("#defenseTag").textContent = "recorded state";
}

/* ---------------- Comparison mode ---------------- */

const COMPARE_PAIRS = {
  "M02-M04": ["M02", "M04"],
  "M02-M03": ["M02", "M03"],
  "M03-M05": ["M03", "M05"],
  "E07-E09": ["E07", "E09"],
  "E13-E15": ["E13", "E15"],
  "E13-E17": ["E13", "E17"],
};

function firstOfficial(condition) {
  return state.index.find((run) => run.condition === condition && run.run_type === "official");
}

async function renderCompare() {
  const panel = $("#comparePanel");
  panel.innerHTML = `<div class="compare-wrap">
    <div class="compare-toolbar">
      <div><h2>Strategy comparison</h2><p class="compare-note">Same condition family, recorded runs, common simulated-time axis.</p></div>
      <select id="comparePair" aria-label="Comparison pair">${Object.keys(COMPARE_PAIRS).map((key) => `<option value="${key}">${key.replace("-", " vs ")}</option>`).join("")}</select>
      <span class="spacer"></span>
      <span class="tag" id="compareTag">official runs</span>
    </div>
    <div class="compare-grid" id="compareBody"><p class="small">Loading recorded runs…</p></div>
    <div class="compare-controls">
      <button id="comparePlay" class="primary">▶ Play comparison</button>
      <button id="compareRestart">Restart</button>
      <input type="range" id="compareSeek" min="0" max="159" value="0" aria-label="Common simulated time">
      <span class="small" id="compareClock">0.00 s</span>
    </div>
    <p class="compare-note" id="compareNote"></p>
  </div>`;
  $("#comparePair").value = state.comparePair;
  $("#comparePair").addEventListener("change", () => {
    state.comparePair = $("#comparePair").value;
    state.compareTick = 0;
    stopComparePlayback();
    loadComparePair();
  });
  $("#comparePlay").addEventListener("click", toggleComparePlay);
  $("#compareRestart").addEventListener("click", () => {
    stopComparePlayback();
    state.compareTick = 0;
    renderCompareBody();
  });
  $("#compareSeek").addEventListener("input", (event) => {
    stopComparePlayback();
    state.compareTick = Number(event.target.value);
    renderCompareBody();
  });
  await loadComparePair();
}

async function loadComparePair() {
  const [leftCondition, rightCondition] = COMPARE_PAIRS[state.comparePair];
  const leftRun = firstOfficial(leftCondition);
  const rightRun = firstOfficial(rightCondition);
  if (!leftRun || !rightRun) {
    $("#compareBody").innerHTML = `<p class="small">Official runs not found for this pair.</p>`;
    return;
  }
  const [left, right] = await Promise.all([
    fetchJSON(`/api/run/${encodeURIComponent(leftRun.run_id)}`),
    fetchJSON(`/api/run/${encodeURIComponent(rightRun.run_id)}`),
  ]);
  state.compareData = { left, right };
  state.compareTick = Math.min(100, Math.max(0, Core.alignedTicks(left.timeline, right.timeline) - 1));
  renderCompareBody();
}

function stopComparePlayback() {
  state.comparePlaying = false;
  if (state.compareRaf) { cancelAnimationFrame(state.compareRaf); state.compareRaf = null; }
  const button = $("#comparePlay");
  if (button) button.textContent = "▶ Play comparison";
}

function toggleComparePlay() {
  if (!state.compareData) return;
  if (state.comparePlaying) { stopComparePlayback(); return; }
  const length = Core.alignedTicks(state.compareData.left.timeline, state.compareData.right.timeline);
  if (state.compareTick >= length - 1) state.compareTick = 0;
  state.comparePlaying = true;
  state.compareLast = performance.now();
  $("#comparePlay").textContent = "⏸ Pause comparison";
  state.compareRaf = requestAnimationFrame(stepCompare);
}

function stepCompare(now) {
  if (!state.comparePlaying || !state.compareData) return;
  const elapsed = Math.max(0, (now - state.compareLast) / 1000);
  state.compareLast = now;
  const length = Core.alignedTicks(state.compareData.left.timeline, state.compareData.right.timeline);
  const clock = { tick: state.compareTick, playing: true, speed: 1, length };
  const next = Core.advance(clock, elapsed);
  state.compareTick = next.tick;
  if (!next.playing) { stopComparePlayback(); renderCompareBody(); return; }
  renderCompareBody();
  state.compareRaf = requestAnimationFrame(stepCompare);
}

function compareMetrics(run) {
  const meta = run.meta;
  const lateral = run.response ? run.response.response.filter((value) => value === "LATERAL_PROTECTION").length : 0;
  return {
    deviation: meta.max_lateral_deviation_m,
    yaw: meta.summary.final_yaw_degree,
    replay: meta.summary.replay_events,
    accepted: meta.summary.replay_commands_accepted,
    lateral,
  };
}

function renderCompareBody() {
  if (!state.compareData) return;
  const { left, right } = state.compareData;
  const length = Core.alignedTicks(left.timeline, right.timeline);
  const tick = Core.clampTick(length, Math.round(state.compareTick));
  const scaleX = Core.scaleFor([...left.vehicle.x, ...right.vehicle.x]);
  const scaleY = Core.scaleFor([...left.vehicle.y, ...right.vehicle.y]);
  const pad = 34;
  const width = Math.max(420, Math.floor((window.innerWidth - 110) / 2));
  const height = Math.max(240, Math.floor(window.innerHeight - 360));
  const spanX = Math.max(scaleX.max - scaleX.min, 1e-6), spanY = Math.max(scaleY.max - scaleY.min, 1e-6);
  const scale = Math.min((width - 2 * pad) / spanX, (height - 2 * pad) / spanY);
  const project = (x, y) => [pad + (x - scaleX.min) * scale, height - pad - (y - scaleY.min) * scale];
  const chart = (run) => {
    const points = run.vehicle.x.map((x, i) => project(x, run.vehicle.y[i]));
    const trail = points.slice(0, tick + 1);
    const current = points[tick];
    const reference = run.meta.category === "replay" ? state.reference : null;
    let inner = `<rect x="0" y="0" width="${width}" height="${height}" fill="#fbfdff"/>`;
    if (reference) {
      const refPoints = reference.x.map((x, i) => project(x, reference.y[i]));
      inner += polyline(refPoints, "#aed6f1", 1.6, "5 4", 0.9);
    }
    inner += polyline(points, "#2e86c1", 1.1, "", 0.2);
    inner += polyline(trail, "#1f4e79", 2.4);
    inner += `<circle cx="${current[0]}" cy="${current[1]}" r="6" fill="#1f4e79" stroke="#fff" stroke-width="2"/>`;
    inner += `<text x="8" y="16" font-size="9" fill="#5d6d7e">shared x/y scale (m)</text>`;
    inner += `<text x="${width - 8}" y="16" text-anchor="end" font-size="9" fill="#1f4e79">t=${run.timeline[tick].toFixed(2)} s</text>`;
    return svgFrame(width, height, inner);
  };
  const metrics = (run) => {
    const value = compareMetrics(run);
    return `<div class="compare-metrics">
      <div class="metric"><b>${fmt(value.deviation, 2, " m")}</b>max deviation</div>
      <div class="metric"><b>${fmt(value.yaw, 2, "°")}</b>final yaw</div>
      <div class="metric"><b>${value.replay ?? "n/a"}</b>replay events · accepted ${value.accepted ?? "n/a"}</div>
      <div class="metric"><b>${value.lateral}</b>lateral protection ticks</div>
    </div>`;
  };
  const runLabel = (run) => `${run.meta.dataset_source} · ${run.meta.block ? `block ${run.meta.block}` : `r${run.meta.repetition}`}`;
  const maxDeviation = Math.max(compareMetrics(left).deviation || 0, compareMetrics(right).deviation || 0);
  const bar = (run) => {
    const value = compareMetrics(run).deviation || 0;
    return `<div class="risk-row" style="grid-template-columns:70px 1fr 60px"><span>${run.meta.condition}</span><div class="bar"><span style="width:${maxDeviation ? (100 * value / maxDeviation).toFixed(1) : 0}%"></span></div><span>${fmt(value, 2, " m")}</span></div>`;
  };
  $("#compareBody").innerHTML = `
    <div class="compare-chart"><h3>${left.meta.condition}<span>${runLabel(left)}</span></h3>${chart(left)}${metrics(left)}</div>
    <div class="compare-chart"><h3>${right.meta.condition}<span>${runLabel(right)}</span></h3>${chart(right)}${metrics(right)}</div>
    <div class="compare-chart" style="grid-column:1/3">
      <h3>Maximum lateral deviation <span>common bar scale</span></h3>${bar(left)}${bar(right)}
      <p class="compare-note">Durations: ${fmt(left.timeline[left.timeline.length - 1], 2, " s")} vs ${fmt(right.timeline[right.timeline.length - 1], 2, " s")}. The common axis starts at each run t=0; the shorter run is not extrapolated.</p>
    </div>`;
  $("#compareSeek").max = String(Math.max(0, length - 1));
  $("#compareSeek").value = String(tick);
  $("#compareClock").textContent = `${left.timeline[tick].toFixed(2)} s / ${right.timeline[tick].toFixed(2)} s`;
  $("#compareNote").textContent = "Aligned by simulated time from each run start. No defense is applied retrospectively to a recorded trajectory, and no counterfactual is computed.";
  $("#compareTag").textContent = `${left.meta.run_type} / ${right.meta.run_type}`;
  state.compareTick = tick;
}

/* ---------------- Scientific results ---------------- */

async function renderResults() {
  if (!state.results) state.results = await fetchJSON("/api/results");
  const analysis = state.results;
  const summary = analysis.condition_summary || {};
  const contrasts = analysis.primary_contrasts || [];
  const detection = analysis.detection || {};
  const riskContrast = contrasts.find((item) => item.name === "risk_mitigation_vs_unprotected") || {};
  const protocolContrast = contrasts.find((item) => item.name === "protocol_prevention_vs_unprotected") || {};
  const integratedContrast = contrasts.find((item) => item.protected === "M05" && item.reference === "M03") || {};
  const riskRelative = (riskContrast.relative_reduction_percent || {}).mean;
  const protocolRelative = (protocolContrast.relative_reduction_percent || {}).mean;
  const riskAbsolute = (riskContrast.absolute_difference_m || {}).mean;
  const riskCi = riskContrast.ci95_absolute_m || [];
  const integratedAbsolute = (integratedContrast.absolute_difference_m || {}).mean;
  const e03 = detection.E03 || {};
  const e14 = detection.E14 || {};
  const cards = [
    [riskRelative === undefined ? "31.2%" : `${riskRelative.toFixed(1)}%`, "M04 vs M02<br>mean per-block reduction"],
    [protocolRelative === undefined ? "95.5%" : `${protocolRelative.toFixed(1)}%`, "M03 vs M02<br>protocol prevention"],
    [riskAbsolute === undefined ? "1.006 m" : `${Math.abs(riskAbsolute).toFixed(3)} m`, `absolute M04 benefit<br>CI [${fmt(riskCi[0], 3)}; ${fmt(riskCi[1], 3)}] m`],
    [integratedAbsolute === undefined ? "+0.026 m" : `${integratedAbsolute >= 0 ? "+" : ""}${integratedAbsolute.toFixed(3)} m`, "M05 vs M03<br>no added physical benefit"],
  ];
  let html = `<div class="results-wrap">
    <div class="panel-head"><h2>Consolidated experimental results</h2><span class="tag">Phase 8 · confirmatory campaign</span></div>
    <div class="results-cards">${cards.map(([value, label]) => `<div class="result-card"><b>${value}</b><small>${label}</small></div>`).join("")}</div>
    <div class="mini-cards">
      <div class="mini"><b>177</b>tests passed</div>
      <div class="mini"><b>60</b>confirmatory runs</div>
      <div class="mini"><b>10</b>paired blocks</div>
      <div class="mini"><b>12</b>final figures</div>
    </div>
    <div class="results-columns">
      <div class="results-block">
        <h3>Condition summary</h3>
        <table class="result-table"><thead><tr><th>Condition</th><th>n</th><th>Max dev. (m)</th><th>Median</th><th>Yaw (°)</th></tr></thead><tbody>`;
  ["M01", "M02", "M03", "M04", "M05", "M06"].forEach((condition) => {
    const entry = summary[condition];
    if (!entry) return;
    const dev = entry.max_lateral_deviation_m;
    html += `<tr><td>${condition}</td><td>${entry.n}</td><td>${fmt(dev.mean, 2)} ± ${fmt(dev.stdev, 2)}</td><td>${fmt(dev.median, 2)}</td><td>${fmt(entry.final_yaw_degree.mean, 2)}</td></tr>`;
  });
  html += `</tbody></table><h3>Paired contrasts</h3><table class="result-table"><thead><tr><th>Contrast</th><th>Δ mean (m)</th><th>95% CI (m)</th><th>Relative</th></tr></thead><tbody>`;
  contrasts.forEach((item) => {
    const name = `${item.protected} − ${item.reference}`;
    const absolute = item.absolute_difference_m || {};
    const ci = item.ci95_absolute_m || [];
    const relative = item.relative_reduction_percent || {};
    const relativeText = ["M05", "M06"].includes(item.protected) ? "unstable" : (relative.mean === undefined ? "n/a" : `${relative.mean.toFixed(1)}%`);
    html += `<tr><td>${name}</td><td>${fmt(absolute.mean, 3)}</td><td>[${fmt(ci[0], 3)}; ${fmt(ci[1], 3)}]</td><td>${relativeText}</td></tr>`;
  });
  html += `</tbody></table>
        <h3>Detection (frozen IDS, message level)</h3>
        <table class="result-table"><thead><tr><th>Scenario</th><th>TP</th><th>FP</th><th>FN</th><th>Precision</th><th>Recall</th><th>FPR</th></tr></thead><tbody>`;
  Object.entries(detection).forEach(([name, value]) => {
    html += `<tr><td>${name}</td><td>${value.tp}</td><td>${value.fp}</td><td>${value.fn}</td><td>${value.precision.toFixed(2)}</td><td>${value.recall.toFixed(2)}</td><td>${pct(value.fpr, 2)}</td></tr>`;
  });
  html += `</tbody></table>
        <h3>Provenance audit</h3>
        <div class="audit-grid">
          <div><b>Phases 3 / 4 / 5</b><span>15 / 18 / 18 valid official runs; checksums and unique IDs verified.</span></div>
          <div><b>Phase 7</b><span>18 M + 3 S06 official; classified exploratory. Reconstruction is high-confidence, not cryptographic.</span></div>
          <div><b>Phase 8</b><span>60 / 60 valid confirmatory runs, 0 invalid; protocol frozen before execution.</span></div>
          <div><b>Preserved</b><span>Invalid smokes remain archived and out of official aggregates.</span></div>
          <div><b>Frozen code</b><span>Protocol ${escapeText((analysis.campaign || {}).code_head || "4d9b44e").slice(0, 7)}; mitigation 2f669da.</span></div>
          <div><b>Aggregation</b><span>One independent run per unit; block-paired contrasts; no pooled or synthetic runs.</span></div>
        </div></div>
      <div class="results-block">
        <h3>Answers to the five questions</h3>
        <div class="qa">
          <div><b>Q1 detection.</b> The IDS detects the observable events but produces false positives and no intent specificity (E03 precision ${fmt(e03.precision, 2)} / FPR ${pct(e03.fpr, 2)}; E14 precision ${fmt(e14.precision, 2)} / FPR ${pct(e14.fpr, 2)}).</div>
          <div><b>Q2 prevention.</b> Authentication prevented 18/18 replay runs, access control 18/18 A1 runs and admission control 6/6 A2 runs; no legitimate operation was blocked.</div>
          <div><b>Q3 risk.</b> rCAN/rCURV separate attempted from consequential outcomes (E04 vs E02); rTTC is physical; rDEADLINE was not exercised; internal A1/A2 states are not observable.</div>
          <div><b>Q4 mitigation.</b> Risk-based mitigation reduced deviation by ${fmt(riskRelative, 1)}% (${fmt(Math.abs(riskAbsolute), 3)} m), partial and smaller than protocol prevention.</div>
          <div><b>Q5 complementarity.</b> M05 did not improve on M03 (${integratedAbsolute >= 0 ? "+" : ""}${fmt(integratedAbsolute, 3)} m, CI includes zero); M06 showed no physical interventions (+0.007 m vs M01).</div>
        </div>
        <h3>Findings and limitations</h3>
        <div class="finding-list">
          <div><b>Main finding:</b> protocol prevention dominates; risk mitigation is partial containment, not a replay blocker.</div>
          <div><b>No negative proof:</b> the M05 result is absence of measurable gain, not proof of equivalence.</div>
          <div><b>No safety proof:</b> zero recorded collisions in this campaign is not a general safety demonstration.</div>
          <div><b>Historical:</b> the exploratory 50% estimate (3 runs) is superseded by 31.2% (10 blocks) and is not a main result.</div>
          <div><b>Limits:</b> CARLA is non-deterministic; vcan is virtual; ECU/sessions are synthetic and shadow-only; 10 blocks do not support definitive generalization; rTTC is not an intrusion detector.</div>
        </div>
        <p class="trace">Source: results/phase8/analysis.json · protocol code ${escapeText((analysis.campaign || {}).code_head || "4d9b44e").slice(0, 7)} · bootstrap 10,000 samples, seed ${(analysis.bootstrap || {}).seed || "20261125"} · reduction is the mean of per-block reductions.</p>
      </div>
    </div>
    <div class="demo-strip">
      ${["M01", "M02", "M03", "M04", "M05", "M06"].map((condition) => {
        const candidates = (analysis.runs || [])
          .filter((run) => run.run_id.split("-")[1] === condition && Number.isFinite(run.max_lateral_deviation_m))
          .sort((a, b) => a.max_lateral_deviation_m - b.max_lateral_deviation_m);
        if (!candidates.length) return "";
        const chosen = candidates[Math.floor((candidates.length - 1) / 2)];
        const entry = state.index.find((run) => run.run_id === chosen.run_id);
        return `<div class="demo-card" title="${escapeText(chosen.run_id)}"><b>${condition} · ${entry && entry.block ? `block ${entry.block}` : "official"}</b><code>${escapeText(chosen.run_id.split("-r")[1] || chosen.run_id.slice(-14))}</code><span>max ${fmt(chosen.max_lateral_deviation_m, 2, " m")} · median selection</span></div>`;
      }).join("")}
    </div>
    <div class="results-bottom">
      <div class="results-block">
        <h3>Evaluation design</h3>
        <div class="bottom-grid">
          <div class="bottom-item"><b>60 / 60</b><span>confirmatory runs valid, 0 invalid</span></div>
          <div class="bottom-item"><b>10 × 6</b><span>randomized blocks × M01–M06</span></div>
          <div class="bottom-item"><b>10,000</b><span>bootstrap samples over blocks, seed 20261125</span></div>
          <div class="bottom-item"><b>${state.summary ? state.summary.runs : 168}</b><span>official, exploratory and smoke artifacts indexed</span></div>
        </div>
      </div>
      <div class="results-block">
        <h3>Recorded overhead</h3>
        <div class="bottom-grid">
          <div class="bottom-item"><b>33–40 µs</b><span>risk monitor per tick</span></div>
          <div class="bottom-item"><b>6.5 µs</b><span>response manager mean · P95 8.6 µs</span></div>
          <div class="bottom-item"><b>32–64 µs</b><span>protocol authentication per frame</span></div>
          <div class="bottom-item"><b>&lt;0.2%</b><span>of the 50 ms control period</span></div>
        </div>
      </div>
      <div class="results-block">
        <h3>Scope and non-claims</h3>
        <p class="small">The unit is the independent recorded run. Relative reduction is the mean of per-block reductions, not the ratio of means. CIs come from a block-preserving bootstrap, not from a calibrated attack probability. The shield only reduces physical consequences; the longitudinal shield remains shadow-only. No collision, lane invasion or fail-safe occurred, but that is not a general safety proof.</p>
      </div>
    </div>
  </div>`;
  $("#resultsPanel").innerHTML = html;
  const figures = [
    "fig1_deviation_distribution", "fig2_paired_m02_m04", "fig3_trajectories", "fig4_m04_commands_authority",
    "fig7_a1_availability", "fig8_a2_resources", "fig9_ids_performance", "fig11_indicators",
  ];
  $("#resultsSide").innerHTML = `<div class="panel-head"><h2>Figures and provenance</h2><span class="tag">PNG / PDF</span></div>
    <div class="figure-grid">${figures.map((name) => `<a href="/figures/${name}.png" target="_blank" rel="noopener" title="${name}.png"><img src="/figures/${name}.png" alt="${name}"><span>${name.replace("fig", "Fig. ").replaceAll("_", " ")}</span></a>`).join("")}</div>
    <p class="trace">Campaign manifest: ${escapeText(((state.provenance || {}).campaign_manifest_sha256 || "adc2e9d…").slice(0, 20))}… · analysis: ${escapeText(((state.provenance || {}).analysis_json_sha256 || "7c3e69c…").slice(0, 20))}…</p>
    <p class="note">Figures are served from the official phase 8 directory. No figure is regenerated or altered by the interface.</p>`;
}

/* ---------------- Deep link and demonstration ---------------- */

async function applyDeepLink() {
  const params = new URLSearchParams(window.location.search);
  const runId = params.get("run");
  if (runId) {
    const entry = state.index.find((item) => item.run_id === runId);
    if (entry) {
      state.category = entry.category;
      $$("#categories button").forEach((button) => button.classList.toggle("active", button.dataset.category === state.category));
      populateConditions();
      $("#conditionSelect").value = entry.condition;
      populateRuns();
      $("#runSelect").value = entry.run_id;
      await loadSelectedRun();
    }
  }
  if (params.get("compare") && COMPARE_PAIRS[params.get("compare")]) {
    state.comparePair = params.get("compare");
    state.mode = "compare";
    setMode("compare");
  }
  if (params.get("tick")) seek(Number(params.get("tick")));
  if (params.get("mode")) setMode(params.get("mode"));
  if (params.get("demo")) startDemo();
}

const DEMO_STEPS = [
  { condition: "M01", category: "replay", tick: 100, mode: "playback", title: "1 · Legitimate operation", text: "Nominal recorded run. No replay and no intervention. The trajectory is reconstructed from vehicle_state; the dashed line is the mean official M01 reference." },
  { condition: "E03", category: "replay", tick: 100, mode: "playback", title: "2 · Replay detected but not prevented", text: "The temporal IDS alerts on the replayed frames, but the applied steering follows the injected command and the trajectory deviates. Risk indicators are the Phase 6 offline monitor." },
  { condition: "E04", category: "replay", tick: 100, mode: "playback", title: "3 · Replay prevented by authentication", text: "Freshness and authentication reject the replay before application. rCAN records the attempt while rCURV remains at the legitimate level." },
  { condition: "M04", category: "replay", tick: 100, mode: "playback", title: "4 · Risk-aware lateral mitigation", text: "Without protocol prevention, rCURV and rTTC drive graded lateral protection. The shield reduces physical consequences but does not block the replay." },
  { condition: "E09", category: "ecu", tick: 45, mode: "playback", title: "5 · ECU availability protection", text: "The unauthenticated disable request is rejected by access control. The synthetic ECU remains OPERATIONAL; no braking loss is simulated." },
  { condition: "E15", category: "sybil", tick: 30, mode: "playback", title: "6 · Session resource protection", text: "Six Sybil requests fail authentication. Legitimate sessions are still admitted; the six logical resources are not exhausted." },
  { condition: "E17", category: "sybil", tick: 28, mode: "playback", title: "7 · Legitimate resource pressure", text: "Authenticated high demand fills capacity and triggers quota/capacity rejections by policy. Saturation is not treated as an attack." },
  { condition: null, category: null, tick: 0, mode: "results", title: "8 · Consolidated results", text: "M04 reduces deviation by 31.2% (CI 23.5–38.0%); authentication reduces 95.5%. M05 adds no measured physical benefit over M03." },
];

function startDemo() {
  state.demoStep = 0;
  $("#demoModal").classList.remove("hidden");
  showDemoStep(0);
}
function closeDemo() { $("#demoModal").classList.add("hidden"); }

async function showDemoStep(step) {
  state.demoStep = clamp(step, 0, DEMO_STEPS.length - 1);
  const item = DEMO_STEPS[state.demoStep];
  $("#demoProgress").textContent = `Step ${state.demoStep + 1} of ${DEMO_STEPS.length}`;
  $("#demoTitle").textContent = item.title;
  $("#demoText").textContent = item.text;
  $("#demoPrev").disabled = state.demoStep === 0;
  $("#demoNext").textContent = state.demoStep === DEMO_STEPS.length - 1 ? "Finish" : "Next";
  $("#demoNext").onclick = state.demoStep === DEMO_STEPS.length - 1 ? closeDemo : () => showDemoStep(state.demoStep + 1);
  if (item.mode === "results") { setMode("results"); return; }
  setMode("playback");
  $$("#categories button").forEach((button) => button.classList.toggle("active", button.dataset.category === item.category));
  state.category = item.category;
  populateConditions();
  $("#conditionSelect").value = item.condition;
  populateRuns();
  const options = $$("#runSelect option");
  const candidates = state.index
    .filter((entry) => entry.condition === item.condition && entry.run_type === "official" && entry.playable !== false && entry.phase === "phase8")
    .sort((a, b) => (a.max_lateral_deviation_m || 0) - (b.max_lateral_deviation_m || 0));
  const chosen = candidates.length ? candidates[Math.floor((candidates.length - 1) / 2)] : null;
  if (chosen && options.some((option) => option.value === chosen.run_id)) $("#runSelect").value = chosen.run_id;
  else if (options.length) $("#runSelect").value = options[0].value;
  await loadSelectedRun();
  pause();
  seek(item.tick);
}

init();
