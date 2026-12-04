/* LLM Capability Atlas — interactive dashboard (vanilla JS, no deps) */
(function () {
  "use strict";
  const A = window.ATLAS;
  const DIMS = A.dims, ND = DIMS.length;
  const DI = {}; DIMS.forEach((d, i) => (DI[d.key] = i));
  const MODELS = A.models, MI = {}; MODELS.forEach((m, i) => (MI[m.id] = i));
  const B = A.benchmarks, BI = {}; B.forEach((b, i) => (BI[b.k] = i));
  const SC = A.scores;

  // ---------- colour: provider/name identity (analysis/09_colors.py) ----------
  // Every model carries a stable OKLab triple derived from its provider's brand hue, the
  // rank of its name-family inside that provider, and the textual distance to its siblings.
  // A global palette of 351 colours cannot also guarantee perceptual separation (measured:
  // hundreds of pairs below ΔE 3), so separation is repaired for the set actually plotted —
  // at most nine models — by nudging chroma/hue a little, never lightness much.
  const DARKBG = () => document.documentElement.getAttribute("data-theme") !== "light";
  function cssVar(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }
  function lab2rgb(L, a, b) {
    const l_ = L + 0.3963377774 * a + 0.2158037573 * b;
    const m_ = L - 0.1055613458 * a - 0.0638541728 * b;
    const s_ = L - 0.0894841775 * a - 1.291485548 * b;
    const l = l_ * l_ * l_, m = m_ * m_ * m_, s3 = s_ * s_ * s_;
    return [
      +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s3,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s3,
      -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s3,
    ];
  }
  const unlin = (v) => (v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(Math.max(v, 0), 1 / 2.4) - 0.055);
  function lab2hex(L, a, b) {
    const rgb = lab2rgb(L, a, b);
    const inG = rgb.every((v) => v >= -0.001 && v <= 1.001);
    const c = rgb.map((v) => Math.max(0, Math.min(255, Math.round(unlin(Math.max(0, Math.min(1, v))) * 255))));
    const hx = "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
    return inG ? hx : hx;   // clipped, but hue survives because 09_colors.py pre-gamut-checked
  }
  const LIGHTEN = (L) => 0.52 + (L - 0.74) * 0.55;   // light theme keeps hue, flips contrast
  function hexOf(id) {
    const m = model(id);
    if (!m) return "#8a8f98";
    const light = !DARKBG();
    if (m.cL != null) return lab2hex(light ? LIGHTEN(m.cL) : m.cL, m.ca, m.cb);
    return (light ? m.colL : m.colD) || "#8a8f98";
  }
  let DISP = {};                       // id -> hex for the currently plotted set
  // Greedy, deterministic separation for the handful of series actually on screen.
  // Each model keeps its provider/name colour unless that colour is already taken; then it
  // walks a fixed ladder of (hue rotation, lightness step) candidates until it is clear of
  // everything placed so far. Same input set -> same output, always.
  // lightness steps first (a same-family shade ladder reads better than a hue jump), then
  // small hue rotations, then both
  const CAND = [[0, 0], [0, 0.065], [0, -0.06], [0, 0.13], [0, -0.12], [-22, 0.06], [22, -0.06],
                [-22, 0.19], [22, -0.18], [-45, 0.10], [45, -0.10], [0, 0.25], [0, -0.24]];
  const SEP = 0.105;                   // OKLab distance we aim for between plotted series (ΔE ≈ 10)
  function repairColors(ids) {
    const keys = ids.filter((v, i) => v && ids.indexOf(v) === i);
    const placed = [];
    const out = {};
    const light = !DARKBG();
    keys.forEach((id) => {
      const m = model(id);
      // separation happens in *display* space, so light-theme lightness compression cannot
      // silently shrink the gaps the ladder just opened
      const b0 = m && m.cL != null ? [light ? LIGHTEN(m.cL) : m.cL, m.ca, m.cb] : [light ? 0.62 : 0.72, 0.05, 0.05];
      const C0 = Math.hypot(b0[1], b0[2]);
      const h0 = Math.atan2(b0[2], b0[1]);
      let pick = null;
      for (let k = 0; k < CAND.length; k++) {
        const dh = (CAND[k][0] * Math.PI) / 180, dL = CAND[k][1];
        const L = Math.max(0.45, Math.min(0.95, b0[0] + dL));
        const c = [L, C0 * Math.cos(h0 + dh), C0 * Math.sin(h0 + dh)];
        const far = placed.every((q) => Math.hypot(c[0] - q[0], c[1] - q[1], c[2] - q[2]) >= SEP);
        if (far || k === CAND.length - 1) { pick = c; break; }
      }
      placed.push(pick);
      out[id] = lab2hex(pick[0], pick[1], pick[2]);
    });
    return out;
  }
  // keep the OKLab of what was drawn, for the radar's hover tooltip colour
  function colorOf(id) { return color(id); }
  function color(id) {
    if (DISP[id]) return DISP[id];
    return hexOf(id);
  }

  // opening view: the three strongest models that have broad direct coverage. Nothing is
  // hard-coded — a refreshed dataset picks a different opening cast, as it should.
  const DEFAULT_SEL = MODELS.filter((m) => m.level != null && m.breadth >= 8 && m.rank)
    .sort((a, b) => b.level - a.level).slice(0, 3).map((m) => m.id);
  const state = {
    sel: DEFAULT_SEL,
    cidx: {},
    tab: "radar",
    opts: { ci: false, est: true },
    mode: "zoom",          // abs | zoom | prof
    corrMode: "resid",     // raw | resid
    hi: null,              // highlighted model id (hover preview or focused series)
    cursor: null,          // hovered dim key
    tSort: { key: "level", dir: -1 },
    tFilter: { q: "", creator: "", open: false },
    sMetric: "pout",
    evByModel: {},
  };
  state.sel.forEach((id, i) => (state.cidx[id] = i));

  // ---------- evidence index ----------
  const evRows = A.evidence.map((r) => ({ mi: r[0], bi: r[1], s: r[2] }));
  const evByModel = {}, evByBench = {};
  evRows.forEach((r) => {
    (evByModel[r.mi] = evByModel[r.mi] || []).push(r);
    (evByBench[r.bi] = evByBench[r.bi] || []).push(r);
  });
  state.evByModel = evByModel;
  const benchRank = {};
  Object.keys(evByBench).forEach((bi) => {
    const arr = evByBench[bi].slice().sort((a, b) => (B[bi].lo ? a.s - b.s : b.s - a.s));
    arr.forEach((r, k) => { benchRank[r.mi + "|" + bi] = { rank: k + 1, n: arr.length }; });
  });

  // ---------- utils ----------
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const f1 = (x) => (x == null || isNaN(x) ? "—" : x.toFixed(1));
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmtCtx = (n) => (!n ? "—" : n >= 1e6 ? (n / 1048576).toFixed(n % 1048576 ? 1 : 0) + "M" : Math.round(n / 1024) + "K");
  const fmtPrice = (p) => (p == null ? "—" : p === 0 ? "free" : p < 0.1 ? "$" + p.toFixed(3) : "$" + p.toFixed(p < 10 ? 2 : 1));
  const tierName = { "-1": "not supported", 0: "estimated", 1: "partial", 2: "measured" };
  const SCALE_SD = 15.5, AMP = 6;   // profile view: 1 scale point of deviation = AMP radial units
  const model = (id) => MODELS[MI[id]];
  function getScore(id, dim) {
    const r = (SC[id] || {})[dim];
    return r || [50, 44, 56, 0, 0];
  }
  function val(id, key) { return getScore(id, key)[0]; }
  function fmtVal(v) {
    if (state.mode !== "prof") return f1(v);
    const d = (v - 50) / AMP;
    return (d > 0 ? "+" : "") + d.toFixed(1);
  }
  function tierClass(t) { return "t" + t; }
  function deltaPts(id, key) { return getScore(id, key)[5] * SCALE_SD; }

  // ---------- tooltip ----------
  const tip = $("#tooltip");
  function showTip(html, ev) {
    tip.innerHTML = html; tip.classList.add("on");
    const r = tip.getBoundingClientRect();
    let x = ev.clientX + 14, y = ev.clientY + 14;
    if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14;
    if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - 14;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  }
  function hideTip() { tip.classList.remove("on"); }

  // =========================================================== SELECTION
  function sameSet(a, b) { return a.length === b.length && a.every((x) => b.includes(x)); }
  function reindex() {
    const old = state.cidx, out = {}, used = new Set();
    state.sel.forEach((id) => { if (old[id] != null) { out[id] = old[id]; used.add(old[id]); } });
    state.sel.forEach((id) => {
      if (out[id] != null) return;
      let k = 0; while (used.has(k)) k++;
      out[id] = k; used.add(k);
    });
    state.cidx = out;
  }
  function setSel(ids) { state.sel = ids.filter((v, i) => ids.indexOf(v) === i); reindex(); renderAll(); }
  function toggle(id) {
    const i = state.sel.indexOf(id);
    if (i >= 0) state.sel.splice(i, 1);
    else state.sel.push(id);          // no ceiling: the user decides how much the screen can hold
    reindex(); renderAll();
  }
  reindex();

  // =========================================================== SIDEBAR
  const PRESET_NAMES = { frontier: "Frontier", efficient: "Efficient", small: "Small / local", open: "Top open-weight", qwen: "Qwen family" };

  function renderSel() {
    $("#selCount").textContent = state.sel.length + " plotted";

    const opts = $("#opts");
    opts.innerHTML = `
      <div style="display:flex;gap:5px;margin:4px 0 6px">
        <button data-mode="abs" class="${state.mode === "abs" ? "on" : ""}" style="flex:1;font-size:12.5px;padding:6px 4px">Absolute</button>
        <button data-mode="zoom" class="${state.mode === "zoom" ? "on" : ""}" style="flex:1;font-size:12.5px;padding:6px 4px">Window</button>
        <button data-mode="prof" class="${state.mode === "prof" ? "on" : ""}" style="flex:1;font-size:12.5px;padding:6px 4px">Profile ±</button>
      </div>
      <div class="tiny" style="margin:0 2px 8px;line-height:1.5">${
        state.mode === "abs" ? "0–100 capability, 50 = median model of the reference set."
        : state.mode === "zoom" ? "one shared min–max zoom of every plotted value (labelled rings). Separates lines that sit on top of each other; ordering unchanged."
        : "deviation from each model's own level, magnified 2.5×. Comparable shapes; the height of the ring means nothing."}</div>
      <label class="opt"><input type="checkbox" id="oEst" ${state.opts.est ? "checked" : ""}> show estimated axes (dashed)</label>
      <label class="opt"><input type="checkbox" id="oCi" ${state.opts.ci ? "checked" : ""}> show 80% uncertainty band</label>
      <div class="tiny" style="margin:7px 2px 0;line-height:1.5">line colour = provider hue (Anthropic clay, OpenAI green, DeepSeek blue, Alibaba violet …), shifted a step when two plotted models would otherwise collide. Same model, same colour, in every view.</div>`;
    opts.querySelectorAll("[data-mode]").forEach((b) => (b.onclick = () => {
      state.mode = b.getAttribute("data-mode"); renderSel(); renderRadar(); renderDimTable();
    }));
    $("#oEst").onchange = (e) => { state.opts.est = e.target.checked; renderRadar(); };
    $("#oCi").onchange = (e) => { state.opts.ci = e.target.checked; renderRadar(); };
  }

  function renderPresets() {
    const pv = $("#presets");
    pv.innerHTML = "";
    Object.keys(A.presets).forEach((k) => {
      const b = document.createElement("button");
      b.textContent = PRESET_NAMES[k] || k;
      b.onclick = () => setSel(A.presets[k]);
      if (sameSet(state.sel, A.presets[k])) b.classList.add("on");
      pv.appendChild(b);
    });
  }

  // ---- search: order-free token matching, so "flash qwen" finds "Qwen3.8-Flash-Next",
  // "qwen38" finds it too (punctuation is stripped from the haystack), and every token has
  // to appear somewhere in the name, id, creator or family.
  const normQ = (s) => String(s || "").toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, " ").trim();
  const squashQ = (s) => String(s || "").toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "");
  function searchHit(m, raw) {
    const q = normQ(raw);
    if (!q) return true;
    const hay = normQ(m.name + " " + m.creator + " " + m.id + " " + (m.family || ""));
    const hayS = squashQ(m.name) + "|" + squashQ(m.creator) + "|" + squashQ(m.id) + "|" + squashQ(m.family || "");
    const toks = q.split(" ");
    return toks.every((t) => hay.indexOf(t) >= 0 || hayS.indexOf(t) >= 0);
  }
  function searchRank(m, raw) {
    const q = normQ(raw);
    if (!q) return 0;
    const n = normQ(m.name), toks = q.split(" ");
    let r = 0;
    if (n.indexOf(q) === 0) r += 4;                 // whole query starts the name
    else if (n.indexOf(q) >= 0) r += 2;             // whole query inside the name
    toks.forEach((t) => { if (n.split(" ").indexOf(t) >= 0) r += 1; });
    return r;
  }

  function renderModelList() {
    const q = state.tFilter.q;
    const list = $("#mList");
    const matches = (m) => searchHit(m, q);
    const pool = MODELS.filter(matches);
    // plotted models stay pinned at the top (subtle: a colour rail + tick, not a second list),
    // but search still filters them out like any other row
    const sel = state.sel.map((id) => MODELS[MI[id]]).filter((m) => m && matches(m));
    const rest = pool.filter((m) => !state.cidx.hasOwnProperty(m.id)).sort((a, b) =>
      q ? (searchRank(b, q) - searchRank(a, q)) || (b.level || 0) - (a.level || 0) : (b.level || 0) - (a.level || 0));
    const rows = sel.concat(rest);
    list.innerHTML = "";
    const frag = document.createDocumentFragment();
    rows.slice(0, 800).forEach((m) => {
      const on = state.cidx.hasOwnProperty(m.id);
      const row = document.createElement("div");
      row.className = "mrow" + (on ? " sel" : "");
      row.setAttribute("data-mid", m.id);
      row.style.setProperty("--c", color(m.id));
      row.innerHTML = `<span class="sw" style="background:${color(m.id)}"></span>
        <span class="nm">${esc(m.name)} <i>${esc(m.creator)}</i></span>
        <span class="sc">${f1(m.level)}</span><span class="tick">${on ? "✓" : ""}</span>`;
      const show = () => { state.hi = m.id; renderRadar(); };
      const hide = () => { state.hi = null; renderRadar(); };
      row.onclick = () => toggle(m.id);
      row.onmouseenter = show;
      row.onmouseleave = hide;
      row.onfocus = show;
      frag.appendChild(row);
    });
    list.appendChild(frag);
    if (!pool.length) list.innerHTML = `<div class="tiny" style="padding:10px 4px">no match</div>`;
    $("#nShown").textContent = pool.length;
  }

  // =========================================================== RADAR
  // the radar is sized from its container, not from a fixed viewBox: on a wide screen the
  // circle should use the vertical room it has instead of floating in a letterboxed SVG
  let RC = { w: 900, h: 760, cx: 450, cy: 380, R: 330 };
  function layoutRadar() {
    const el = $("#radarSvg");
    const w = Math.max(420, Math.round(el.clientWidth || 900));
    const h = Math.max(360, Math.round(el.clientHeight || 700));
    const padX = Math.max(74, Math.min(124, w * 0.085));   // room for "LongCtx" / "Creative"
    const padY = Math.max(40, Math.min(58, h * 0.07));     // room for the top/bottom labels
    RC = { w, h, cx: w / 2, cy: h / 2, R: Math.max(110, Math.min(w / 2 - padX, h / 2 - padY)) };
  }
  const RINGS = {
    abs: [[20, "20"], [40, "40"], [60, "60"], [80, "80"], [100, "100"]],
    zoom: [[0.12, null], [0.34, null], [0.56, null], [0.78, null], [1, null]],
    prof: [[0.14, "−6"], [0.32, "−3"], [0.5, "level"], [0.68, "+3"], [0.86, "+6"]],
  };
  let ZW = [40, 90];
  function zoomWin() {
    const vs = [];
    // a hovered, unticked model has to fit in the window too, or it would be drawn clipped
    const ids = state.sel.concat(state.hi && !state.cidx.hasOwnProperty(state.hi) ? [state.hi] : []);
    ids.forEach((id) => DIMS.forEach((d) => { const s = getScore(id, d.key); if (s[3] >= 0) vs.push(s[0]); }));
    if (!vs.length) return [40, 90];
    let lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs);
    if (hi - lo < 8) { const c = (hi + lo) / 2; lo = c - 4; hi = c + 4; }
    const pad = (hi - lo) * 0.12;
    return [Math.max(0, lo - pad), Math.min(100, hi + pad)];
  }
  // radial fraction of R for a display value in 0..100 space
  function frac(v0) {
    if (state.mode === "zoom") {
      const f = 0.1 + 0.9 * ((v0 - ZW[0]) / (ZW[1] - ZW[0] || 1));
      return Math.max(0.02, Math.min(1.02, f));
    }
    if (state.mode === "prof") return Math.max(0.02, Math.min(1, v0 / 100));
    return Math.max(0.02, Math.min(1, v0 / 100));
  }
  // value that gets plotted for a model/axis, expressed in 0..100 radial space
  function plotVal(id, key, which) {
    const s = getScore(id, key);
    if (state.mode === "prof") {
      const d = which === "hi" ? s[5] + s[6] : which === "lo" ? s[5] - s[6] : s[5];
      return 50 + d * SCALE_SD * AMP;
    }
    const v = which === "hi" ? s[2] : which === "lo" ? s[1] : s[0];
    return v;
  }
  function pt(i, v0) {
    const a = -Math.PI / 2 + (i * 2 * Math.PI) / ND;
    const r = RC.R * frac(v0);
    return [RC.cx + Math.cos(a) * r, RC.cy + Math.sin(a) * r];
  }
  function pathFor(id, which) {
    let d = "";
    DIMS.forEach((dim, i) => {
      const p = pt(i, plotVal(id, dim.key, which));
      d += (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1);
    });
    return d + "Z";
  }

  function renderRadar() {
    layoutRadar();
    ZW = state.mode === "zoom" ? zoomWin() : ZW;
    // a hovered model is previewed even when it is not ticked
    const ghost = state.hi && !state.cidx.hasOwnProperty(state.hi) ? state.hi : null;
    const plotIds = state.sel.concat(ghost ? [ghost] : []);
    DISP = repairColors(plotIds);
    const dimming = state.hi && !ghost;
    const svg = $("#radarSvg");
    svg.setAttribute("viewBox", `0 0 ${RC.w} ${RC.h}`);
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    let h = "";
    const rings = RINGS[state.mode];
    rings.forEach((r, k) => {
      const f = state.mode === "abs" ? r[0] / 100 : r[0];
      h += `<circle class="ring" cx="${RC.cx}" cy="${RC.cy}" r="${(RC.R * f).toFixed(1)}" stroke-width="${k === rings.length - 1 ? 1.3 : 1}"/>`;
    });
    DIMS.forEach((d, i) => {
      const p = pt(i, 100);
      h += `<line class="spoke" x1="${RC.cx}" y1="${RC.cy}" x2="${p[0].toFixed(1)}" y2="${p[1].toFixed(1)}"/>`;
    });
    // centre anchor
    h += `<circle cx="${RC.cx}" cy="${RC.cy}" r="1.6" fill="var(--fg3)"/>`;

    // models
    plotIds.forEach((id) => {
      const c = color(id);
      const dimmed = dimming && state.hi !== id;
      const op = dimmed ? 0.18 : ghost === id ? 0.95 : 1;
      if (state.opts.ci) {
        // one annulus between the low and the high polygon (even-odd fill): reads as a soft
        // halo around the line instead of two competing dashed outlines
        const dHi = pathFor(id, "hi"), dLo = pathFor(id, "lo");
        if (dHi !== dLo) {
          h += `<path d="${dHi}${dLo}" fill="${c}" fill-rule="evenodd" fill-opacity="${dimmed ? 0.03 : ghost === id ? 0.11 : 0.07}" stroke="none"/>`;
        }
      }
      // a filled area per series gets muddy fast; keep it faint and let the stroke carry the line
      // stacked fills turn the middle of the circle to mud: fade each series as the set grows
      const fop = state.mode === "prof" ? 0.012 : Math.min(0.055, 0.17 / Math.max(1, plotIds.length));
      h += `<path d="${pathFor(id, "mid")}" style="fill:${c};fill-opacity:${fop};opacity:${op}" stroke="none"/>`;
      for (let i = 0; i < ND; i++) {
        const j = (i + 1) % ND;
        const si = getScore(id, DIMS[i].key), sj = getScore(id, DIMS[j].key);
        const naEdge = si[3] < 0 || sj[3] < 0;
        const measured = si[3] >= 1 && sj[3] >= 1;
        if (!measured && !state.opts.est) continue;
        const p = pt(i, plotVal(id, DIMS[i].key, "mid")), q = pt(j, plotVal(id, DIMS[j].key, "mid"));
        h += `<line x1="${p[0].toFixed(1)}" y1="${p[1].toFixed(1)}" x2="${q[0].toFixed(1)}" y2="${q[1].toFixed(1)}"
          stroke="${c}" stroke-width="${state.hi === id ? 3.2 : 2.4}" stroke-opacity="${op * (naEdge ? 0.25 : measured ? 1 : 0.6)}"
          stroke-linecap="round" ${measured ? "" : naEdge ? 'stroke-dasharray="1 5"' : 'stroke-dasharray="5 4"'}/>`;
      }
      DIMS.forEach((d, i) => {
        const s = getScore(id, d.key), p = pt(i, plotVal(id, d.key, "mid"));
        if (s[3] === 0 && !state.opts.est) return;
        const na = s[3] < 0;
        const r = state.hi === id ? 5.4 : 4.2;
        h += na
          ? `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3" class="vtx-na" stroke-opacity="${op}" data-m="${id}" data-d="${d.key}"/>`
          : `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="${r}" fill="${s[3] === 0 ? "var(--panel)" : c}" stroke="${c}"
             stroke-width="1.6" stroke-opacity="${op}" data-m="${id}" data-d="${d.key}" class="vtx" style="cursor:pointer"/>`;
      });
    });
    // ring labels last, so the polygons never cover them
    rings.forEach((r) => {
      const f = state.mode === "abs" ? r[0] / 100 : r[0];
      let lab = r[1];
      if (state.mode === "zoom") {
        const v = ZW[0] + (f - 0.1) / 0.9 * (ZW[1] - ZW[0]);
        lab = v >= 10 ? v.toFixed(0) : v.toFixed(1);
      }
      if (!lab) return;
      h += `<text class="ring-lbl" x="${RC.cx + 6}" y="${(RC.cy - RC.R * f + 13).toFixed(1)}" style="paint-order:stroke;stroke:var(--bg);stroke-width:3px;stroke-linejoin:round">${lab}</text>`;
    });
    // axis labels
    DIMS.forEach((d, i) => {
      const a = -Math.PI / 2 + (i * 2 * Math.PI) / ND;
      const ca = Math.cos(a), sa = Math.sin(a);
      const fs = Math.max(11.5, Math.min(19, RC.R / 21));
      const rl = RC.R + (Math.abs(ca) > 0.45 ? 17 + fs * 0.25 : 20 + fs * 0.3);
      const x = RC.cx + ca * rl, y = RC.cy + sa * rl;
      const anchor = ca > 0.25 ? "start" : ca < -0.25 ? "end" : "middle";
      const dy = sa < -0.5 ? -4 : sa > 0.6 ? 14 : 6;
      const active = state.cursor === d.key;
      h += `<text class="axis-lbl" x="${x.toFixed(1)}" y="${(y + dy).toFixed(1)}" text-anchor="${anchor}"
        style="font-size:${fs.toFixed(1)}px;${active ? "fill:var(--fg)" : ""}" data-axis="${d.key}">${esc(d.short)}</text>`;
      let sub = state.mode === "prof" && state.hi ? "" : "n" + d.nDirect;
      if (state.mode === "prof" && state.hi) {
        const sv = deltaPts(state.hi, d.key);
        sub = (sv > 0 ? "+" : "") + sv.toFixed(1);
      }
      h += `<text class="axis-sub" x="${x.toFixed(1)}" y="${(y + dy + fs * 0.78).toFixed(1)}" text-anchor="${anchor}" data-axis="${d.key}">${sub}</text>`;
    });
    svg.innerHTML = h;

    svg.querySelectorAll("[data-axis]").forEach((el) => {
      const k = el.getAttribute("data-axis");
      el.addEventListener("mousemove", (ev) => {
        const d = DIMS[DI[k]];
        showTip(`<b>${esc(d.label)}</b><div class="tiny" style="margin:3px 0 4px">${esc(d.blurb)}</div>
          <div class="tiny">${d.nDirect} of ${MODELS.length} models have direct evidence</div>
          <div class="tiny" style="color:var(--acc);margin-top:4px">click for evidence ▸</div>`, ev);
      });
      el.addEventListener("mouseleave", hideTip);
      el.addEventListener("click", () => openDrawer(k, state.sel[0]));
    });
    svg.querySelectorAll("[data-m]").forEach((el) => {
      el.addEventListener("mousemove", (ev) => {
        const id = el.getAttribute("data-m"), k = el.getAttribute("data-d");
        const m = model(id), s = getScore(id, k), d = DIMS[DI[k]];
        showTip(`<b style="color:${color(id)}">${esc(m.name)}</b> · ${esc(d.short)}<br>
          <span style="font-family:var(--mono);font-size:15px">${f1(s[0])}</span>
          <span class="tiny"> [${f1(s[1])}–${f1(s[2])}]</span><br>
          <span class="tiny">${tierName[s[3]]}${s[3] === 0 ? " (no direct benchmark)" : s[3] < 0 ? " — modality has no " + (k === "video" ? "video" : "image") + " input" : ""}
          ${state.mode !== "prof" && s[3] !== 0 ? " · " + (deltaPts(id, k) > 0 ? "+" : "") + deltaPts(id, k).toFixed(1) + " vs own level" : ""}</span>`, ev);
      });
      el.addEventListener("mouseleave", hideTip);
      el.addEventListener("click", () => openDrawer(el.getAttribute("data-d"), el.getAttribute("data-m")));
    });
  }

  // ---------- legend: a vertical column to the right of the circle ----------
  function modeNote() {
    return state.mode === "zoom"
      ? `ring scale ${ZW[0].toFixed(0)}–${ZW[1].toFixed(0)} · one shared min–max zoom`
      : state.mode === "prof" ? "deviation from each model's own level · ±8 pts reaches the rim"
        : "absolute 0–100 · 50 = median model";
  }
  function topDim(id) {
    const ms = DIMS.filter((d) => getScore(id, d.key)[3] > 0);
    const pool = ms.length ? ms : DIMS;
    return pool.slice().sort((a, b) => getScore(id, b.key)[0] - getScore(id, a.key)[0])[0].key;
  }
  function renderLegend() {
    const el = $("#legend");
    if (!el) return;
    const meta = A.meta || {};
    el.innerHTML =
      `<div class="lgHead"><span>Plotted</span><b>${state.sel.length}</b></div>` +
      `<div class="lgList">` +
      (state.sel.length
        ? state.sel.slice().sort((a, b) => (model(b).level || 0) - (model(a).level || 0)).map((id) => {
            const m = model(id);
            return `<div class="lgi" data-id="${id}" title="${esc(m.creator)} · ${f1(m.level)} level">
              <i style="background:${color(id)}"></i><span class="lgn">${esc(m.name)}</span>
              <b class="lgl">${f1(m.level)}</b><button class="lgx" data-x="${id}" title="remove">×</button></div>`;
          }).join("")
        : `<div class="tiny" style="padding:4px 2px 8px">tick models in the sidebar to plot them</div>`) +
      `</div>` +
      `<div class="lgFoot"><div class="tiny">${modeNote()}</div>
        <div class="tiny" style="opacity:.8">colour = provider hue · hover a name for a preview</div>
        <div class="tiny" style="opacity:.65">${meta.nModels || MODELS.length} models · ${meta.nBenchmarks || "—"} benchmarks · ${(meta.nScores || 0).toLocaleString()} scores · BenchLM.ai (CC BY-NC 4.0)</div>
      </div>`;
    el.querySelectorAll(".lgi").forEach((r) => {
      const id = r.getAttribute("data-id");
      r.onmouseenter = () => { state.hi = id; renderRadar(); };
      r.onmouseleave = () => { state.hi = null; renderRadar(); };
      r.onclick = (e) => { if (e.target.closest(".lgx")) return; openDrawer(topDim(id), id); };
    });
    el.querySelectorAll("[data-x]").forEach((b) => (b.onclick = (e) => {
      e.stopPropagation(); toggle(b.getAttribute("data-x"));
    }));
  }

  // =========================================================== DIM TABLE
  function renderDimTable() {
    const el = $("#dimTable");
    if (!state.sel.length) { el.innerHTML = ""; return; }
    let h = `<table><thead><tr><th style="width:210px">Dimension</th>` +
      state.sel.map((id) => `<th class="num"><span style="color:${color(id)}">${esc(model(id).name)}</span></th>`).join("") +
      `<th class="num" style="width:130px">spread</th></tr></thead><tbody>`;
    DIMS.forEach((d) => {
      const vals = state.sel.map((id) => val(id, d.key));
      const spread = Math.max.apply(null, vals) - Math.min.apply(null, vals);
      h += `<tr><td><div style="font-weight:650">${esc(d.label)}</div>
        <div class="tiny">${d.nDirect} models measured</div></td>`;
      state.sel.forEach((id) => {
        const s = getScore(id, d.key);
        h += `<td class="cell" data-model="${id}" data-dim="${d.key}">
          <div class="v ${tierClass(s[3])}">${s[3] < 0 ? "n/a" : f1(s[0])}<span class="mk ${tierClass(s[3])}">${s[3] === 2 ? "●" : s[3] === 1 ? "◐" : s[3] < 0 ? "·" : "○"}</span></div>
          <div class="ci">${s[3] < 0 ? "no " + (d.key === "video" ? "video" : "image") + " input"
            : (s[3] === 0 ? "inferred " : "") + "[" + f1(s[1]) + "–" + f1(s[2]) + "]"}
            ${s[3] > 0 ? " · " + (deltaPts(id, d.key) > 0 ? "+" : "") + deltaPts(id, d.key).toFixed(1) : ""}</div></td>`;
      });
      h += `<td class="num"><div class="mini">${state.sel.map((id) => {
        const v = Math.max(2, ((val(id, d.key) - 15) / 85) * 100);
        return `<i style="width:${(v / state.sel.length).toFixed(1)}%;background:${color(id)};opacity:.9"></i>`;
      }).join("")}</div><span class="tiny">${spread.toFixed(1)} pts</span></td></tr>`;
    });
    h += `<tr><td><b>Overall level</b><div class="tiny">general capability factor</div></td>` +
      state.sel.map((id) => `<td class="num"><b style="font-family:var(--mono);font-size:16px">${f1(model(id).level)}</b>
        <div class="tiny">rank #${model(id).rank || "—"} of ${model(id).nGen}</div></td>`).join("") + `<td></td></tr>`;
    h += `</tbody></table>
      <div class="tiny" style="margin-top:8px">● measured &nbsp; ◐ partial (single family) &nbsp; ○ inferred from other axes &nbsp; · &nbsp;
      bracketed = 80% credible interval &nbsp;·&nbsp; signed value = deviation from the model's own level (its profile)</div>`;
    el.innerHTML = h;
    el.querySelectorAll("td.cell").forEach((td) => {
      td.onclick = () => openDrawer(td.getAttribute("data-dim"), td.getAttribute("data-model"));
      td.onmouseenter = () => { state.cursor = td.getAttribute("data-dim"); renderRadar(); };
      td.onmouseleave = () => { state.cursor = null; renderRadar(); };
    });
  }

  // =========================================================== TABLE VIEW
  function renderTable() {
    const f = state.tFilter;
    let rows = MODELS.filter((m) => (!f.creator || m.creator === f.creator) && (!f.open || m.open) &&
      searchHit(m, f.q));
    const k = state.tSort.key, dir = state.tSort.dir;
    rows.sort((a, b) => {
      let x = a[k], y = b[k];
      if (k === "name" || k === "creator") return dir * String(x).localeCompare(String(y));
      x = x == null ? -Infinity : x; y = y == null ? -Infinity : y;
      return dir * (x - y);
    });
    const th = (key, label, num) => `<th class="${num ? "num" : ""}" data-sort="${key}" style="cursor:pointer;white-space:nowrap">${label}${k === key ? (dir < 0 ? " ↓" : " ↑") : ""}</th>`;
    let h = `<table><thead><tr>${th("rank", "#", 1)}${th("name", "Model")}${th("creator", "Provider")}${th("release", "Released", 1)}${th("level", "Level", 1)}
      ${th("breadth", "Axes", 1)}${th("nBench", "Benches", 1)}${th("pout", "$/M out", 1)}${th("ctx", "Context", 1)}${th("tps", "tok/s", 1)}
      <th>capability profile (K Rs M C SWE Ag Res Wk In LC V Vd Ml Cr)</th></tr></thead><tbody>`;
    rows.forEach((m) => {
      const on = state.cidx.hasOwnProperty(m.id);
      h += `<tr data-id="${m.id}" style="cursor:pointer;${on ? "background:var(--selbg)" : ""}">
        <td class="num">${m.rank || "—"}</td>
        <td><i class="cdot" style="background:${color(m.id)}"></i><span style="font-weight:${on ? 650 : 400}">${esc(m.name)}</span>
          ${m.open ? '<span class="badge open">open</span>' : ""}${m.breadth <= 2 ? '<span class="badge spec">spec</span>' : ""}
          ${m.breadth < 5 ? '<span class="badge thin">thin</span>' : ""}</td>
        <td class="tiny">${esc(m.creator)}</td>
        <td class="num tiny" style="white-space:nowrap">${esc((m.release || "—").slice(0, 7))}</td>
        <td class="num">${f1(m.level)}</td><td class="num">${m.breadth}</td><td class="num">${m.nBench}</td>
        <td class="num">${fmtPrice(m.pout)}</td><td class="num">${fmtCtx(m.ctx)}</td><td class="num">${m.tps ? Math.round(m.tps) : "—"}</td>
        <td><div class="mini" style="height:13px">${DIMS.map((d) => {
          const s = getScore(m.id, d.key);
          const v = Math.max(2, ((s[0] - 15) / 85) * 100);
          return `<i title="${d.short} ${f1(s[0])}" style="width:${(v / 14).toFixed(2)}%;background:${s[3] > 0 ? color(m.id) : "var(--line2)"};opacity:${s[3] > 0 ? 0.9 : 0.6}"></i>`;
        }).join("")}</div></td></tr>`;
    });
    h += `</tbody></table>`;
    $("#tableView").innerHTML = `<div class="card"><h3>All ${rows.length} models</h3>
      <div class="cap">Sorted by ${k} ${dir < 0 ? "descending" : "ascending"} · click a row to add/remove it from the radar · bar profile: measured = bright, inferred = faint</div>${h}</div>`;
    $$("#tableView th[data-sort]").forEach((el) => (el.onclick = () => {
      const key = el.getAttribute("data-sort");
      if (state.tSort.key === key) state.tSort.dir *= -1; else state.tSort = { key, dir: key === "name" || key === "creator" ? 1 : -1 };
      renderTable();
    }));
    $$("#tableView tbody tr").forEach((tr) => (tr.onclick = () => toggle(tr.getAttribute("data-id"))));
  }

  // =========================================================== EVIDENCE DRAWER
  function openDrawer(dimKey, modelId) {
    if (!modelId) modelId = state.sel[0] || MODELS[0].id;
    const d = DIMS[DI[dimKey]], m = model(modelId), s = getScore(modelId, dimKey);
    const fams = A.families.filter((f) => f.dim === dimKey).sort((a, b) => b.n - a.n);
    const evs = (evByModel[MI[modelId]] || []).filter((r) => B[r.bi].dim === dimKey)
      .sort((a, b) => B[b.bi].n - B[a.bi].n);
    const inferred = s[3] === 0;
    let h = `<div class="dh"><div><h2>${esc(m.name)}</h2>
      <div class="tiny">${esc(m.creator)} · ${s[3] === -1 ? "not supported" : s[3] === 0 ? "estimated" : s[3] === 1 ? "partial evidence" : "measured"} · ${esc(d.label)}</div></div>
      <button class="close" id="closeDrawer">×</button></div>
      <div class="stat"><div><b>${f1(s[0])}</b><span>capability score (0–100)</span></div>
      <div><b>${s[3] < 0 ? "n/a" : f1(s[1]) + "–" + f1(s[2])}</b><span>80% credible interval</span></div>
      <div><b>${s[4].toFixed(2)}</b><span>evidence mass (families)</span></div>
      <div><b>${(deltaPts(modelId, dimKey) > 0 ? "+" : "") + deltaPts(modelId, dimKey).toFixed(1)}</b><span>vs own level</span></div></div>`;
    if (inferred) {
      h += `<div class="sect"><h4>Why there is no direct measurement</h4>
        <p style="color:var(--fg2);font-size:13px">No benchmark in this dimension was reported for ${esc(m.name)} in the source data.
        The value is predicted from the model's measured dimensions using the empirical correlation structure
        (ridge regression on the 14-dimensional profile, then pooled with the model's overall level).</p></div>`;
    }
    h += `<div class="sect"><h4>Benchmarks for this axis${evs.length ? " · " + esc(m.name) : ""}</h4>`;
    if (evs.length) {
      h += `<table><thead><tr><th>Benchmark</th><th class="num">raw</th><th class="num">rank</th>
        <th class="num">median</th><th class="num">n</th><th class="num">a</th><th>source</th></tr></thead><tbody>` +
        evs.map((r) => {
          const b = B[r.bi], rk = benchRank[r.mi + "|" + r.bi] || {};
          const med = benchMedian(r.bi);
          return `<tr><td>${esc(b.name)}<div class="tiny">${esc(b.fam)} · ${esc(b.fmt || "")}</div></td>
            <td class="num" style="font-size:14px">${f1(r.s)}${b.lo ? "<div class='tiny'>lower better</div>" : ""}</td>
            <td class="num tiny">${rk.rank}/${rk.n}</td><td class="num tiny">${med == null ? "—" : f1(med)}</td>
            <td class="num tiny">${b.n}</td><td class="num tiny">${b.a == null ? "—" : b.a.toFixed(2)}</td>
            <td class="tiny">${b.url ? `<a href="${esc(b.url)}" target="_blank" rel="noreferrer">${esc(b.pub || "paper")}</a>` : esc(b.pub || "—")}</td></tr>`;
        }).join("") + `</tbody></table>`;
    } else {
      h += `<div class="tiny">no benchmarks in this axis for this model</div>`;
    }
    if (!evs.length) {
      h += `<h4 style="margin-top:14px">Benchmarks that define this axis (population)</h4>` +
        `<table><thead><tr><th>Benchmark</th><th class="num">n</th><th class="num">median</th><th class="num">a</th></tr></thead><tbody>` +
        B.filter((b) => b.dim === dimKey).sort((a, b) => b.n - a.n).slice(0, 12).map((b) =>
          `<tr><td>${esc(b.name)}<div class="tiny">${esc(b.fam)}</div></td><td class="num tiny">${b.n}</td>
           <td class="num tiny">${benchMedian(BI[b.k]) == null ? "—" : f1(benchMedian(BI[b.k]))}</td>
           <td class="num tiny">${b.a ? b.a.toFixed(2) : "—"}</td></tr>`).join("") + `</tbody></table>`;
    }
    h += `</div>`;
    h += `<div class="sect"><h4>What this axis measures</h4><p style="color:var(--fg2);font-size:13px">${esc(d.blurb)}</p></div>`;
    h += `<div class="sect"><h4>Evaluation instruments grouped into this axis (${fams.length} families)</h4>
      <table><thead><tr><th>Family</th><th class="num">n</th><th class="num">a</th><th>benchmarks</th></tr></thead><tbody>` +
      fams.map((f) => `<tr><td style="font-family:var(--mono);font-size:12px">${esc(f.fam)}</td>
        <td class="num tiny">${f.n}</td><td class="num tiny">${f.a == null ? "—" : f.a.toFixed(2)}</td>
        <td class="tiny">${f.benches.map(esc).join(", ")}</td></tr>`).join("") + `</tbody></table>
      <div class="tiny" style="margin-top:6px">a = fitted discrimination: how strongly this benchmark separates models on the latent scale (1.0 = average). Families collapse mirrors of the same evaluation (e.g. AA and Vals runs of GPQA) so a single instrument is not double-counted.</div>`;
    h += `</div>`;
    h += `<div class="sect"><h4>Model context</h4><div class="kv">
      <span class="k">overall level</span><span>${f1(m.level)} · rank #${m.rankAll || m.rank} of ${MODELS.length} models (all tiers)</span>
      <span class="k">benchmarks reported</span><span>${m.nBench} raw results · ${m.breadth}/14 axes measured</span>
      <span class="k">params</span><span>${m.pTot ? m.pTot + "B" + (m.pAct ? " total / " + m.pAct + "B active" : "") : "—"}${m.pSrc ? ` <span class="tiny">(${esc(m.pSrc)})</span>` : ""}</span>
      <span class="k">context</span><span>${fmtCtx(m.ctx)}</span>
      <span class="k">price</span><span>${fmtPrice(m.pin)} in / ${fmtPrice(m.pout)} out per M tokens${m.priceTier ? ` <span class="tiny">· ${esc(m.priceTier)} tier</span>` : ""}</span>
      <span class="k">speed</span><span>${m.tps ? Math.round(m.tps) + " tok/s · " + m.ttft + "s TTFT" : "—"}</span>
      <span class="k">modality</span><span>${esc(m.modality)}</span>
      <span class="k">license</span><span>${esc(m.lic || (m.open ? "—" : "proprietary"))}${m.licSrc ? ` <span class="tiny">(${esc(m.licSrc)})</span>` : ""}</span>
      <span class="k">series</span><span>${esc(m.family || "—")}</span>
      <span class="k">released</span><span>${esc(m.release || "—")}</span>
      </div></div>`;
    h += `<div class="sect"><h4>Other models selected on this axis</h4><table><tbody>` +
      state.sel.filter((x) => x !== modelId).map((x) => {
        const t = getScore(x, dimKey);
        return `<tr data-jump="${x}"><td><span style="color:${color(x)}">${esc(model(x).name)}</span></td>
          <td class="num">${f1(t[0])}</td><td class="num tiny">${t[3] === 0 ? "inferred" : "[" + f1(t[1]) + "–" + f1(t[2]) + "]"}</td></tr>`;
      }).join("") + `</tbody></table><div class="tiny">click a row to open its evidence</div></div>`;
    const dr = $("#drawer");
    dr.innerHTML = h;
    dr.classList.add("on");
    $("#closeDrawer").onclick = () => dr.classList.remove("on");
    dr.querySelectorAll("[data-jump]").forEach((r) => (r.onclick = () => openDrawer(dimKey, r.getAttribute("data-jump"))));
  }

  const medCache = {};
  function benchMedian(bi) {
    if (bi in medCache) return medCache[bi];
    const arr = (evByBench[bi] || []).map((r) => r.s).filter((x) => x != null).sort((a, b) => a - b);
    medCache[bi] = arr.length ? arr[Math.floor(arr.length / 2)] : null;
    return medCache[bi];
  }

  // =========================================================== CORRELATIONS
  function renderCorr() {
    const M = state.corrMode === "raw" ? A.corr.m : A.corr.mr, N = M.length, cell = 40, pad = 150;
    const ctrl = $("#corrCtl");
    ctrl.innerHTML = `<button data-cm="raw" class="${state.corrMode === "raw" ? "on" : ""}">raw scores</button>
      <button data-cm="resid" class="${state.corrMode === "resid" ? "on" : ""}">beyond the level factor</button>
      <span class="tiny" style="margin-left:10px">${state.corrMode === "raw"
        ? "everything correlates with everything: one general capability factor dominates (mean r " + meanR(A.corr.m).toFixed(2) + ")"
        : "deviations from each model's own level (mean r " + meanR(A.corr.mr).toFixed(2) + ") — which axes still move together once overall strength is removed"}</span>`;
    ctrl.querySelectorAll("[data-cm]").forEach((b) => (b.onclick = () => { state.corrMode = b.getAttribute("data-cm"); renderCorr(); }));
    const w = pad + N * cell + 8, h = pad + N * cell + 8;
    let s = `<svg id="corrSvg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}">`;
    const col = (r) => {
      const t = Math.max(-1, Math.min(1, r));
      if (t >= 0) return `rgba(70,150,220,${0.12 + 0.8 * t})`;
      return `rgba(230,110,90,${0.12 + 0.75 * -t})`;
    };
    DIMS.forEach((d, i) => {
      s += `<text class="cl" x="${pad - 8}" y="${pad + i * cell + cell / 2 + 3}" text-anchor="end">${esc(d.short)}</text>`;
      s += `<text class="cl" x="${pad + i * cell + cell / 2}" y="${pad - 8}" text-anchor="start" transform="rotate(-55 ${pad + i * cell + cell / 2} ${pad - 8})">${esc(d.short)}</text>`;
      DIMS.forEach((e, j) => {
        const r = M[i][j];
        s += `<rect x="${pad + j * cell}" y="${pad + i * cell}" width="${cell - 2}" height="${cell - 2}" rx="3"
          fill="${col(r)}"><title>${esc(d.short)} × ${esc(e.short)}: r=${r}</title></rect>`;
        if (cell >= 34) s += `<text class="cc" x="${pad + j * cell + (cell - 2) / 2}" y="${pad + i * cell + (cell - 2) / 2}" fill="${Math.abs(r) > 0.55 ? "#0b0e14" : "var(--fg2)"}">${r.toFixed(2).replace("0.", ".")}</text>`;
      });
    });
    s += `</svg>`;
    $("#corrWrap").innerHTML = s;

    const ranked = DIMS.map((d, i) => {
      const others = DIMS.map((e, j) => ({ e, r: M[i][j] })).filter((x) => x.e.key !== d.key);
      const avg = others.reduce((a, b) => a + b.r, 0) / others.length;
      const mx = others.slice().sort((a, b) => b.r - a.r)[0];
      return { d, avg, mx };
    }).sort((a, b) => a.avg - b.avg);
    $("#corrTable").innerHTML = `<table><thead><tr><th>Axis</th><th class="num">mean r</th>
      <th>most distinct from</th><th class="num">r</th><th>most redundant with</th><th class="num">r</th></tr></thead><tbody>` +
      ranked.map((r) => {
        const mn = DIMS.map((e, j) => ({ e, r: A.corr.m[DI[r.d.key]][j] })).filter((x) => x.e.key !== r.d.key).sort((a, b) => a.r - b.r)[0];
        return `<tr><td><b>${esc(r.d.label)}</b></td><td class="num">${r.avg.toFixed(2)}</td>
          <td class="tiny">${esc(mn.e.short)}</td><td class="num tiny">${mn.r.toFixed(2)}</td>
          <td class="tiny">${esc(r.mx.e.short)}</td><td class="num tiny">${r.mx.r.toFixed(2)}</td></tr>`;
      }).join("") + `</tbody></table>
      <div class="tiny" style="margin-top:8px">Computed on the ${A.corr.n} models with ≥8 measured axes. The shared general factor dominates
      the raw matrix (mean r ${meanR(A.corr.m).toFixed(2)}), so the level-adjusted matrix is the informative one for profile claims.
      Residual correlations are small and should be read as hints, not established structure.</div>`;
  }
  function meanR(m) {
    let t = 0, n = 0;
    m.forEach((row, i) => row.forEach((v, j) => { if (i < j) { t += v; n++; } }));
    return t / n;
  }

  // =========================================================== SCATTER
  function renderScatter() {
    const key = state.sMetric;
    const pts = MODELS.filter((m) => m.level != null && m[key] != null && m[key] > 0 && m.breadth >= 3);
    const logx = key !== "tps";
    const xs = pts.map((m) => (logx ? Math.log10(m[key]) : m[key]));
    const xmin = Math.min.apply(null, xs), xmax = Math.max.apply(null, xs);
    const W = 920, H = 540, L = 64, R = 18, T = 16, Bo = 44;
    const sx = (v) => L + ((logx ? Math.log10(v) : v) - xmin) / (xmax - xmin) * (W - L - R);
    const lv = pts.map((m) => m.level);
    const lvs = lv.slice().sort((a, b) => a - b);
    const p5 = lvs[Math.floor(lvs.length * 0.05)];
    const ymin = Math.max(15, Math.floor((p5 - 2) / 5) * 5);
    const ymax = Math.min(100, Math.ceil((Math.max.apply(null, lv) + 3) / 5) * 5);
    const ystep = ymax - ymin > 50 ? 10 : 5;
    const sy = (v) => H - Bo - (v - ymin) / (ymax - ymin) * (H - T - Bo);
    const bg = cssVar("--bg") || "#0b0e14";
    let s = `<svg id="scatterSvg" viewBox="0 0 ${W} ${H}">`;
    for (let v = ymin; v <= ymax; v += ystep) {
      s += `<line class="grid2" x1="${L}" y1="${sy(v)}" x2="${W - R}" y2="${sy(v)}"/><text class="axl" x="${L - 8}" y="${sy(v) + 3}" text-anchor="end">${v}</text>`;
    }
    const ticks = key === "pout" || key === "pin" ? [0.05, 0.1, 0.3, 1, 3, 10, 30, 100] : key === "ctx" ? [64000, 128000, 256000, 512000, 1048576, 2097152] : [10, 30, 100, 300, 1000];
    ticks.filter((t) => (logx ? Math.log10(t) : t) >= xmin && (logx ? Math.log10(t) : t) <= xmax).forEach((t) => {
      s += `<line class="ax" x1="${sx(t)}" y1="${T}" x2="${sx(t)}" y2="${H - Bo}"/>
        <text class="axl" x="${sx(t)}" y="${H - Bo + 16}" text-anchor="middle">${key === "ctx" ? fmtCtx(t) : key === "tps" ? t : "$" + t}</text>`;
    });
    s += `<text class="axl" x="${L}" y="${H - 8}">${key === "pout" ? "output price, $ per 1M tokens (log)" : key === "pin" ? "input price, $ per 1M tokens (log)" : key === "ctx" ? "context window" : "output speed, tokens/s"}</text>
      <text class="axl" x="${L - 48}" y="${T + 8}" transform="rotate(-90 ${L - 48} ${T + 8})" text-anchor="end">capability level</text>`;
    pts.forEach((m) => {
      const on = state.cidx.hasOwnProperty(m.id);
      const c = color(m.id);            // provider hue everywhere, so the same model keeps its colour across views
      const r = on ? 5.6 : m.open ? 3.2 : 2.8;
      s += `<circle cx="${sx(m[key]).toFixed(1)}" cy="${sy(m.level).toFixed(1)}" r="${r}"
        fill="${m.open ? bg : c}" fill-opacity="${on ? 1 : m.open ? 0.9 : 0.5}" stroke="${c}" stroke-width="${on ? 2 : m.open ? 1.7 : 1.3}"
        stroke-opacity="${on ? 1 : 0.75}" data-id="${m.id}" class="sp" style="cursor:pointer"><title>${esc(m.name)} — ${f1(m.level)} · ${fmtPrice(m[key])}${key !== "ctx" && key !== "tps" ? "/M" : ""}</title></circle>`;
      if (on) s += `<text class="axl" x="${sx(m[key]) + 9}" y="${sy(m.level) + 4}" style="fill:${c};font-size:11.5px;font-weight:600">${esc(m.name)}</text>`;
    });
    s += `</svg>`;
    $("#scatterWrap").innerHTML = s;
    $$("#scatterWrap circle.sp").forEach((el) => (el.onclick = () => toggle(el.getAttribute("data-id"))));
    const cand = pts.filter((m) => m.breadth >= 6 && m.level > 45);
    const best = cand.slice().sort((a, b) => b.level / Math.sqrt(b[key]) - a.level / Math.sqrt(a[key])).slice(0, 6);
    // legend for the encoding that the colours no longer carry
    $('#scatterWrap').insertAdjacentHTML("beforeend",
      `<div class="tiny" style="display:flex;gap:16px;padding:2px 6px 0"><span><svg width="12" height="12"><circle cx="6" cy="6" r="4.2" fill="none" stroke="var(--fg2)" stroke-width="1.7"/></svg> open-weight</span>
       <span><svg width="12" height="12"><circle cx="6" cy="6" r="4" fill="var(--fg2)"/></svg> proprietary</span>
       <span>colour = provider</span></div>`);
    $("#scatterNotes").innerHTML = `<table><thead><tr><th>Best capability per unit of ${key === "tps" ? "speed" : key === "ctx" ? "context" : "cost"}</th>
      <th class="num">level</th><th class="num">${key === "pout" ? "$/M out" : key}</th><th class="num">params</th></tr></thead><tbody>` +
      best.map((m) => `<tr><td>${esc(m.name)} ${m.open ? '<span class="badge open">open</span>' : ""}</td>
        <td class="num">${f1(m.level)}</td><td class="num">${key === "ctx" ? fmtCtx(m[key]) : fmtPrice(m[key])}</td>
        <td class="num tiny">${m.pTot ? m.pTot + "B" : "—"}</td></tr>`).join("") + `</tbody></table>`;
  }

  // =========================================================== THEME / SIDEBAR
  function setTheme(t) {
    document.documentElement.setAttribute("data-theme", t === "light" ? "light" : "dark");
    DISP = {};
    try { localStorage.setItem("atlas-theme", t); } catch (e) {}
    renderAll();
  }
  function toggleTheme() { setTheme(document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light"); }
  function setSide(on) {
    document.body.classList.toggle("sideOff", !on);
    $("#btnSide").classList.toggle("on", on);
    try { localStorage.setItem("atlas-side", on ? "1" : "0"); } catch (e) {}
    renderRadar();
  }

  // =========================================================== TABS
  const TZ = () => { if (window.ATLAS_I18N) window.ATLAS_I18N.apply(); };   // re-translate fresh DOM
  function renderAll() {
    renderSel(); renderPresets(); renderModelList();
    renderRadar(); renderLegend(); renderDimTable();
    if (state.tab === "table") renderTable();
    if (state.tab === "corr") renderCorr();
    if (state.tab === "scatter") renderScatter();
    TZ();
  }
  function setTab(t) {
    state.tab = t;
    if (location.hash.replace("#", "").split("?")[0] !== t) history.replaceState(null, "", "#" + t);
    $$("#tabs button[data-tab]").forEach((b) => b.classList.toggle("on", b.getAttribute("data-tab") === t));
    $$(".view").forEach((v) => v.classList.toggle("on", v.id === "view-" + t));
    const dw = $("#drawer"); if (dw) dw.classList.remove("on");
    if (t === "table") renderTable();
    if (t === "corr") renderCorr();
    if (t === "scatter") renderScatter();
    if (t === "radar") { renderRadar(); renderLegend(); }
    TZ();
  }

  // =========================================================== BOOT
  function boot() {
    const q0 = new URLSearchParams((location.hash || "").split("?")[1] || "");
    let theme = q0.get("theme");
    if (!theme) { try { theme = localStorage.getItem("atlas-theme"); } catch (e) {} }
    if (!theme) theme = window.matchMedia && matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", theme === "light" ? "light" : "dark");

    let sideOn = q0.get("side") ? q0.get("side") !== "0" : (() => { try { const v = localStorage.getItem("atlas-side"); return v == null ? true : v === "1"; } catch (e) { return true; } })();
    document.body.classList.toggle("sideOff", !sideOn);
    $("#btnSide").classList.toggle("on", sideOn);
    $("#btnSide").onclick = () => setSide(document.body.classList.contains("sideOff"));
    $("#btnTheme").onclick = toggleTheme;

    $("#search").addEventListener("input", (e) => { state.tFilter.q = e.target.value; renderModelList(); });
    const creators = Array.from(new Set(MODELS.map((m) => m.creator))).sort();
    $("#tcreator").innerHTML = `<option value="">all providers (${creators.length})</option>` +
      creators.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");
    $("#tcreator").onchange = (e) => { state.tFilter.creator = e.target.value; renderTable(); };
    $("#tq").addEventListener("input", (e) => { state.tFilter.q = e.target.value; renderTable(); });
    $("#topen").onchange = (e) => { state.tFilter.open = e.target.checked; renderTable(); };
    $("#smetric").onchange = (e) => { state.sMetric = e.target.value; renderScatter(); };
    $$("#tabs button[data-tab]").forEach((b) => (b.onclick = () => setTab(b.getAttribute("data-tab"))));

    const meta = A.meta || {};
    const sub = $("#hdrSub");
    if (sub) sub.textContent = `${ND} evidence-derived axes · ${meta.nModels || MODELS.length} models · December 2026`;
    $("#hdrMeta").textContent = `${meta.nModels || MODELS.length} models · ${meta.nBenchmarks || "—"} benchmarks · ${(meta.nScores || 0).toLocaleString()} scores · data ${meta.generated || ""}`;

    const h = (location.hash || "").replace("#", "").split("?")[0];
    if (q0.get("m") === "prof") state.mode = "prof";
    if (q0.get("m") === "abs") state.mode = "abs";
    setTab(["radar", "table", "corr", "scatter", "method"].includes(h) ? h : "radar");
    renderAll();
    if (q0.get("d")) { const p = q0.get("d").split(":"); openDrawer(p[0], p[1]); }
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") $("#drawer").classList.remove("on");
      if (e.target && /input|select|textarea/i.test(e.target.tagName)) return;
      if (e.key === "/") { e.preventDefault(); $("#search").focus(); }
      if (e.key === "b") setSide(document.body.classList.contains("sideOff"));
      if (e.key === "t") toggleTheme();
    });
    let raf = 0;
    window.addEventListener("resize", () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        if (state.tab === "radar") renderRadar();
        if (state.tab === "corr") renderCorr();
        if (state.tab === "scatter") renderScatter();
      });
    });
    // hash edits / back-forward should move the UI (goto with only a hash change does not reload)
    window.addEventListener("hashchange", () => {
      const qh = new URLSearchParams((location.hash || "").split("?")[1] || "");
      const th = (location.hash || "").replace("#", "").split("?")[0];
      if (["radar", "table", "corr", "scatter", "method"].includes(th) && th !== state.tab) setTab(th);
      if (qh.get("m") === "prof" && state.mode !== "prof") { state.mode = "prof"; renderSel(); renderRadar(); }
      if (qh.get("m") === "abs" && state.mode !== "abs") { state.mode = "abs"; renderSel(); renderRadar(); }
      if (qh.get("d")) { const p = qh.get("d").split(":"); openDrawer(p[0], p[1]); }
      const qt = qh.get("theme");
      if (qt && document.documentElement.getAttribute("data-theme") !== (qt === "light" ? "light" : "dark")) {
        setTheme(qt === "light" ? "light" : "dark");
      }
    });
  }
  window.addEventListener("error", (e) => {
    const d = document.createElement("div");
    d.style.cssText = "position:fixed;left:0;right:0;bottom:0;background:#7a1d1d;color:#fff;padding:10px;z-index:999;font:12px monospace";
    d.textContent = "JS error: " + e.message + " @ " + e.filename + ":" + e.lineno;
    document.body.appendChild(d);
  });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
