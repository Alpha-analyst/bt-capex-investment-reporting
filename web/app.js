/* BT capex & investment reporting pack: front end. Data: data/model.json (built by build.py). */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const fmt = (v, d = 0) => (v == null || isNaN(v)) ? "–" : (v < 0 ? "−" : "") + Math.abs(v).toLocaleString("en-GB", { maximumFractionDigits: d, minimumFractionDigits: d });
  const gbp = (v, d = 0) => (v == null || isNaN(v)) ? "–" : (v < 0 ? "−£" : "£") + Math.abs(v).toLocaleString("en-GB", { maximumFractionDigits: d, minimumFractionDigits: d });
  const pct = (v, d = 1) => (v == null || isNaN(v)) ? "–" : (v < 0 ? "−" : (v > 0 ? "+" : "")) + Math.abs(v * 100).toFixed(d) + "%";
  const pctPlain = (v, d = 1) => (v == null || isNaN(v)) ? "–" : (v * 100).toFixed(d) + "%";
  const signed = (v, d = 0) => (v > 0 ? "+" : "") + fmt(v, d);
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const LABEL = { adj_revenue: "Adjusted revenue", adj_ebitda: "Adjusted EBITDA", capex: "Capex (excl. spectrum)", normalised_fcf: "Normalised FCF" };
  const PERIOD = { FY25: "FY25", FY26: "FY26", H1FY26: "H1 FY26", H1FY27: "H1 FY27", FY27E: "FY27E", FY28E: "FY28E", FY29E: "FY29E" };
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  let M;

  // ---------- tooltip
  const tip = $("#tip");
  function bindTip(el, html) {
    el.addEventListener("mousemove", e => { tip.innerHTML = html; tip.classList.add("on");
      tip.style.left = Math.min(e.clientX + 14, innerWidth - 290) + "px"; tip.style.top = (e.clientY + 14) + "px"; });
    el.addEventListener("mouseleave", () => tip.classList.remove("on"));
  }

  // ---------- svg helpers
  const NS = "http://www.w3.org/2000/svg";
  function svg(w, h) { const s = document.createElementNS(NS, "svg"); s.setAttribute("viewBox", `0 0 ${w} ${h}`); s.setAttribute("role", "img"); return s; }
  function el(tag, attrs, parent, text) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; parent && parent.appendChild(e); return e; }
  function niceTicks(lo, hi, n = 5) {
    const span = hi - lo || 1, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
    const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => span / s <= n) || mag * 10;
    const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(v); return out;
  }
  function roundedBar(parent, x, y, w, h, fill, roundTop) {
    const r = Math.min(4, w / 2, h);
    if (h <= 0) return el("rect", { x, y, width: w, height: 0.5, fill }, parent);
    const d = roundTop
      ? `M${x},${y + h} V${y + r} Q${x},${y} ${x + r},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h} Z`
      : `M${x},${y} V${y + h - r} Q${x},${y + h} ${x + r},${y + h} H${x + w - r} Q${x + w},${y + h} ${x + w},${y + h - r} V${y} Z`;
    return el("path", { d, fill }, parent);
  }

  function waterfall(host, steps, opts = {}) {
    const W = 640, H = 330, m = { l: 56, r: 12, t: 22, b: 78 };
    const s = svg(W, H); host.innerHTML = ""; host.appendChild(s);
    let run = 0; const bars = [];
    steps.forEach(st => {
      if (st.type === "total") { bars.push({ ...st, y0: 0, y1: st.value }); run = st.value; }
      else { const a = run, b = run + st.value; bars.push({ ...st, y0: Math.min(a, b), y1: Math.max(a, b) }); run = b; }
    });
    const totals = bars.filter(b => b.type === "total").map(b => b.y1);
    const all = bars.flatMap(b => [b.y0, b.y1]);
    let lo = Math.min(...all), hi = Math.max(...all);
    const truncated = Math.min(...totals) > 0 && opts.truncate !== false;
    if (truncated) { lo = Math.min(...bars.filter(b => b.type !== "total").map(b => b.y0), Math.min(...totals) * 0.97); } else lo = Math.min(lo, 0);
    const pad = (hi - lo) * 0.08; lo -= truncated ? pad : 0; hi += pad;
    const y = v => m.t + (H - m.t - m.b) * (1 - (v - lo) / (hi - lo));
    niceTicks(lo, hi).forEach(t => { el("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), stroke: css("--line") }, s);
      el("text", { x: m.l - 8, y: y(t) + 4, "text-anchor": "end", "font-size": 11, fill: css("--muted") }, s, fmt(t)); });
    const bw = (W - m.l - m.r) / bars.length, gap = Math.max(6, bw * 0.28);
    bars.forEach((b, i) => {
      const x = m.l + i * bw + gap / 2, w = bw - gap;
      const top = b.type === "total" ? Math.max(b.y1, lo) : b.y1, bot = b.type === "total" ? Math.max(lo, 0 > lo ? 0 : lo) : b.y0;
      const fill = b.type === "total" ? css("--total") : (b.value >= 0 ? css("--up") : css("--down"));
      const node = roundedBar(s, x, y(top), w, Math.max(0.5, y(bot) - y(top)), fill, b.type === "total" || b.value >= 0);
      const lab = b.type === "total" ? fmt(b.value) : signed(b.value);
      el("text", { x: x + w / 2, y: y(top) - 5, "text-anchor": "middle", "font-size": 11, fill: css("--ink"), "font-weight": b.type === "total" ? 700 : 400 }, s, lab);
      const tx = el("text", { x: x + w / 2, y: H - m.b + 14, "text-anchor": "end", "font-size": 11, fill: css("--muted"), transform: `rotate(-32 ${x + w / 2} ${H - m.b + 14})` }, s, b.label.replace(/\n/g, " "));
      const hit = el("rect", { x: m.l + i * bw, y: m.t, width: bw, height: H - m.t - m.b, fill: "transparent" }, s);
      bindTip(hit, `<b>${esc(b.label)}</b><br>${b.type === "total" ? "Total" : "Change"}: ${b.type === "total" ? gbp(b.value) + "m" : (b.value >= 0 ? "+" : "") + gbp(b.value) + "m"}`);
    });
    if (truncated) el("text", { x: m.l, y: 12, "font-size": 10.5, fill: css("--muted") }, s, "Axis starts above zero to show the changes");
  }

  function hbars(host, rows, f) {
    const W = 620, rowH = 34, H = rows.length * rowH + 10, lw = 200;
    const s = svg(W, H); host.innerHTML = ""; host.appendChild(s);
    const max = Math.max(...rows.map(r => r.value)) * 1.15;
    rows.forEach((r, i) => {
      const y = 6 + i * rowH, w = (W - lw - 60) * r.value / max;
      el("text", { x: 0, y: y + 18, "font-size": 12.5, fill: css("--ink") }, s, r.label);
      const fill = r.label.startsWith("Virgin") ? css("--s2") : css("--s1");
      el("rect", { x: lw, y: y + 4, width: w, height: 20, rx: 4, fill }, s);
      el("text", { x: lw + w + 8, y: y + 18, "font-size": 12.5, "font-weight": 700, fill: css("--ink") }, s, f(r.value));
    });
  }

  function lines(host, series, xs, opts = {}) {
    const W = 640, H = 300, m = { l: 56, r: 110, t: 16, b: 34 };
    const s = svg(W, H); host.innerHTML = ""; host.appendChild(s);
    const vals = series.flatMap(se => se.values).concat(opts.ref ? [opts.ref.value] : []);
    let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * 0.12 || 10; lo -= pad; hi += pad;
    if (opts.zero) lo = Math.min(lo, 0);
    const x = i => m.l + (W - m.l - m.r) * (xs.length === 1 ? 0.5 : i / (xs.length - 1));
    const y = v => m.t + (H - m.t - m.b) * (1 - (v - lo) / (hi - lo));
    niceTicks(lo, hi).forEach(t => { el("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), stroke: css("--line") }, s);
      el("text", { x: m.l - 8, y: y(t) + 4, "text-anchor": "end", "font-size": 11, fill: css("--muted") }, s, fmt(t)); });
    xs.forEach((lab, i) => el("text", { x: x(i), y: H - 10, "text-anchor": "middle", "font-size": 11, fill: css("--muted") }, s, lab));
    if (opts.ref) { el("line", { x1: m.l, x2: W - m.r, y1: y(opts.ref.value), y2: y(opts.ref.value), stroke: css("--muted"), "stroke-dasharray": "4 4" }, s);
      el("text", { x: m.l + 4, y: y(opts.ref.value) - 6, "font-size": 10.5, fill: css("--muted") }, s, opts.ref.label); }
    series.forEach(se => {
      el("path", { d: se.values.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join(" "), fill: "none", stroke: se.color, "stroke-width": se.bold ? 3 : 2 }, s);
      se.values.forEach((v, i) => { el("circle", { cx: x(i), cy: y(v), r: 4.5, fill: se.color, stroke: "#fff", "stroke-width": 2 }, s); });
      const last = se.values.length - 1;
      el("text", { x: x(last) + 10, y: y(se.values[last]) + 4, "font-size": 11.5, fill: css("--ink") }, s, `${se.name} ${opts.f ? opts.f(se.values[last]) : fmt(se.values[last])}`);
    });
    xs.forEach((lab, i) => {
      const hit = el("rect", { x: x(i) - 30, y: m.t, width: 60, height: H - m.t - m.b, fill: "transparent" }, s);
      bindTip(hit, `<b>${esc(lab)}</b><br>` + series.map(se => `${esc(se.name)}: ${opts.f ? opts.f(se.values[i]) : fmt(se.values[i])}`).join("<br>"));
    });
  }

  function cashChart(host, rows) {
    const W = 640, H = 280, m = { l: 56, r: 14, t: 14, b: 30 };
    const s = svg(W, H); host.innerHTML = ""; host.appendChild(s);
    let cum = 0; const cums = rows.map(r => (cum += r.cash));
    const vals = rows.map(r => r.cash).concat(cums, [0]);
    let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
    const bw = (W - m.l - m.r) / rows.length;
    const x = i => m.l + i * bw + bw / 2, y = v => m.t + (H - m.t - m.b) * (1 - (v - lo) / (hi - lo));
    niceTicks(lo, hi).forEach(t => { el("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), stroke: t === 0 ? css("--muted") : css("--line") }, s);
      el("text", { x: m.l - 8, y: y(t) + 4, "text-anchor": "end", "font-size": 11, fill: css("--muted") }, s, fmt(t)); });
    rows.forEach((r, i) => {
      const top = Math.max(0, r.cash), bot = Math.min(0, r.cash);
      el("rect", { x: x(i) - bw * 0.32, y: y(top), width: bw * 0.64, height: Math.max(0.5, y(bot) - y(top)), rx: 2, fill: r.cash >= 0 ? css("--up") : css("--down") }, s);
      if (i % 5 === 0) el("text", { x: x(i), y: H - 10, "text-anchor": "middle", "font-size": 11, fill: css("--muted") }, s, "Yr " + r.year);
      const hit = el("rect", { x: x(i) - bw / 2, y: m.t, width: bw, height: H - m.t - m.b, fill: "transparent" }, s);
      bindTip(hit, `<b>Year ${r.year}</b><br>Take-up ${pctPlain(r.takeup)}<br>Cash ${gbp(r.cash, 1)}<br>Cumulative ${gbp(cums[i], 1)}`);
    });
    el("path", { d: cums.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join(" "), fill: "none", stroke: css("--navy"), "stroke-width": 2 }, s);
        el("text", { x: m.l + 8, y: m.t + 10, "font-size": 11.5, fill: css("--ink") }, s, "Bars: annual cash per premise (£) · line: cumulative");
  }

  function table(host, head, rows, opts = {}) {
    const cls = opts.cls || (() => "");
    host.innerHTML = `<table><thead><tr>${head.map((h, i) => `<th class="${i === 0 ? "l" : ""}">${h}</th>`).join("")}</tr></thead><tbody>${
      rows.map(r => `<tr class="${cls(r)}">${r.cells.map((c, i) => `<td class="${i === 0 || (opts.left || []).includes(i) ? "l" : ""}">${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  }

  // ---------- panels
  function overview() {
    const k = M.kpis;
    const tiles = [["Adjusted revenue", k.revenue, k.revenue_chg], ["Adjusted EBITDA", k.ebitda, k.ebitda_chg], ["Capex (excl. spectrum)", k.capex, k.capex_chg], ["Normalised FCF", k.nfcf, k.nfcf_chg]];
    $("#kpis").innerHTML = tiles.map(([l, v, c]) => `<div class="kpi"><div class="v">${gbp(v)}m</div><div class="l">${l}</div><div class="d">${pct(c)} vs H1 FY26</div></div>`).join("");
    $("#commentary").innerHTML = M.commentary.map(c => `<li>${esc(c)}</li>`).join("");
    hbars($("#intensity"), M.capex_intensity, v => pctPlain(v));
    const rows = [];
    ["adj_revenue", "adj_ebitda", "capex", "normalised_fcf"].forEach(m => {
      const cur = M.units.H1FY27[m], prev = Object.fromEntries(M.units.H1FY26[m].map(r => [r.line, r.value]));
      cur.forEach(r => rows.push({ total: r.line === "Group", derived: r.kind === "derived",
        cells: [r.line === "Group" ? `<b>${LABEL[m]}</b>` : r.line, fmt(prev[r.line]), fmt(r.value), signed(r.value - (prev[r.line] ?? 0)), prev[r.line] ? pct((r.value - prev[r.line]) / Math.abs(prev[r.line])) : "–"] }));
    });
    table($("#overviewTable"), ["£m", "H1 FY26", "H1 FY27", "Change", "%"], rows, { cls: r => r.total ? "total" : (r.derived ? "derived" : "") });
  }

  function variance() {
    const sel = $("#varMetric");
    if (!sel.options.length) Object.entries(LABEL).forEach(([k, v]) => sel.add(new Option(v, k)));
    const m = sel.value, per = $("#varPeriod").value;
    const [prev, cur] = per === "h1" ? ["H1FY26", "H1FY27"] : ["FY25", "FY26"];
    const prevRows = Object.fromEntries(M.units[prev][m].map(r => [r.line, r.value]));
    const steps = [{ label: PERIOD[prev], value: prevRows.Group, type: "total" }];
    M.units[cur][m].forEach(r => { if (r.line !== "Group") steps.push({ label: r.line.replace(" (derived)", "*"), value: r.value - (prevRows[r.line] ?? 0), type: "delta" }); });
    steps.push({ label: PERIOD[cur], value: M.units[cur][m].find(r => r.line === "Group").value, type: "total" });
    $("#varTitle").textContent = `${LABEL[m]} bridge, ${PERIOD[prev]} → ${PERIOD[cur]} (£m)`;
    waterfall($("#varChart"), steps);
    const list = (per === "h1" ? M.variance_h1 : M.variance_fy).filter(r => r.metric === m);
    const favourable = r => m === "capex" ? r.change < 0 : r.change > 0;
    table($("#varTable"), ["Line", PERIOD[prev], PERIOD[cur], "Change", "%", ""], list.map(r => ({ total: r.line === "Group", derived: r.kind === "derived",
      cells: [r.line, fmt(r.prior), fmt(r.current), signed(r.change), pct(r.change_pct), r.change === 0 ? "" : `<span class="pill ${favourable(r) ? "fav" : "adv"}">${favourable(r) ? "Fav" : "Adv"}</span>`] })),
      { cls: r => r.total ? "total" : (r.derived ? "derived" : "") });
  }

  function cash() {
    waterfall($("#fcfChart"), M.bridges.h1_fcf);
    waterfall($("#fy26Chart"), M.bridges.fy26_ebitda_to_fcf, { truncate: false });
    table($("#bvaTable"), ["Metric", "FY27 guidance", "Budget (mid)", "H1 share", "H1 budget", "H1 actual", "Variance", "", "H2 needed"],
      M.budget_vs_actual.map(r => ({ cells: [r.metric_label, `${fmt(r.fy_guidance_low)}–${fmt(r.fy_guidance_high)}`, fmt(r.fy_budget_mid), pctPlain(r.h1_share), fmt(r.h1_budget),
        fmt(r.h1_actual), signed(r.variance), `<span class="pill ${r.favourable ? "fav" : "adv"}">${r.favourable ? "Fav" : "Adv"}</span>`, fmt(r.h2_required_mid)] })));
  }

  function rebase() {
    const rev = M.representation.rows.find(r => r.metric === "adj_revenue");
    waterfall($("#rebaseChart"), [
      { label: "May 2026 (mid)", value: (rev.may_low + rev.may_high) / 2, type: "total" },
      { label: "International out", value: rev.international_proxy, type: "delta" },
      { label: "Other changes", value: rev.unexplained_after_mapping, type: "delta" },
      { label: "Nov 2026 (mid)", value: (rev.nov_low + rev.nov_high) / 2, type: "total" }]);
    table($("#rebaseTable"), ["Guidance (£m)", "May 2026", "Nov 2026", "Naive change", "International", "Unexplained"],
      M.representation.rows.map(r => ({ cells: [LABEL[r.metric] || "Adjusted UK service revenue", r.may_low === r.may_high ? "c." + fmt(r.may_low) : `${fmt(r.may_low)}–${fmt(r.may_high)}`,
        r.nov_low === r.nov_high ? "c." + fmt(r.nov_low) : `${fmt(r.nov_low)}–${fmt(r.nov_high)}`, signed(r.naive_change_mid), signed(r.international_proxy), signed(r.unexplained_after_mapping)] })));
    table($("#mapTable"), ["Old line (FY26 and May guidance)", "New line (from H1 FY27)", "Treatment"],
      M.representation.mapping.map(r => ({ cells: [esc(r.old_line), esc(r.new_line), esc(r.treatment)] })), { left: [1, 2] });
  }

  // FTTP
  const SL = [
    ["build_cost", "Build cost per premise (£)", 200, 700, 10, v => gbp(v)],
    ["connect_cost", "Connection cost (£)", 200, 700, 10, v => gbp(v)],
    ["wholesale_arpu", "Wholesale ARPU (£/month)", 12, 26, 0.5, v => gbp(v, 1)],
    ["incremental_share", "Incremental revenue share", 0.2, 0.8, 0.05, v => pctPlain(v, 0)],
    ["opex_saving", "Opex saving (£/line/yr)", 0, 60, 1, v => gbp(v)],
    ["terminal_takeup", "Terminal take-up", 0.45, 0.85, 0.01, v => pctPlain(v, 0)],
    ["discount_rate", "Discount rate", 0.05, 0.12, 0.0025, v => pctPlain(v, 2)],
  ];
  let fInp;
  function fttpSet(name) {
    const s = M.fttp.scenarios[name].inputs; fInp = { ...s };
    document.querySelectorAll("#fttpScen button").forEach(b => b.classList.toggle("on", b.dataset.s === name));
    SL.forEach(([k]) => { const r = $(`#sl_${k}`); r.value = fInp[k]; r.dispatchEvent(new Event("input")); });
  }
  function fttpRun() {
    const res = FTTP.evaluate(fInp);
    $("#fttpResults").innerHTML = [["NPV per premise", gbp(res.npv)], ["IRR", res.irr == null ? "n/a" : pctPlain(res.irr)],
      ["Payback", res.payback == null ? "none" : res.payback.toFixed(1) + " yrs"], ["Depreciation (25 yrs)", gbp(fInp.build_cost / 25) + "/yr"]]
      .map(([l, v]) => `<div><div class="v">${v}</div><div class="l">${l}</div></div>`).join("");
    cashChart($("#fttpChart"), res.rows);
  }
  function fttp() {
    const kp = M.fttp.kpis;
    const h1 = kp.find(k => k.period === "H1FY27"), fy = kp.find(k => k.period === "FY26"), mk = M.fttp.market;
    $("#fttpKpis").innerHTML = [[`${h1.premises_passed_m}m`, "Premises passed", "H1 FY27; target 25m by March 2027"], [`${h1.connections_m}m`, "FTTP connections", `${pctPlain(h1.takeup_derived)} take-up (reported ${h1.takeup_reported_pct}%)`],
      [`${fy.built_in_period_m}m`, "Built in FY26", `${h1.built_in_period_m}m in H1 FY27`], [`${mk.uk_full_fibre_takeup_pct}%`, "UK full-fibre take-up", "All networks, Ofcom Dec 2026"], [gbp(M.fttp.naive_capex_per_premise), "Openreach capex ÷ premises built", "FY26; upper bound"]]
      .map(([v, l, d]) => `<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div><div class="d">${d}</div></div>`).join("");
    const sc = $("#fttpScen"); sc.innerHTML = ["bear", "base", "bull"].map(s => `<button data-s="${s}">${s}</button>`).join("");
    sc.addEventListener("click", e => e.target.dataset.s && fttpSet(e.target.dataset.s));
    $("#sliders").innerHTML = SL.map(([k, l, lo, hi, st]) => `<div class="slider"><label for="sl_${k}">${l}</label><input type="range" id="sl_${k}" min="${lo}" max="${hi}" step="${st}"><output id="o_${k}"></output></div>`).join("");
    SL.forEach(([k, , , , , f]) => $(`#sl_${k}`).addEventListener("input", e => { fInp[k] = parseFloat(e.target.value); $(`#o_${k}`).textContent = f(fInp[k]); fttpRun(); }));
    fttpSet("base");
    const g = M.fttp.sensitivity, mx = 600;
    const colour = v => { const a = Math.min(1, Math.abs(v) / mx); return v >= 0 ? `rgba(37,125,224,${0.12 + a * 0.6})` : `rgba(236,70,71,${0.12 + a * 0.6})`; };
    $("#heat").innerHTML = `<table class="heat"><thead><tr><th class="l">Take-up ↓ / build cost →</th>${g.build_costs.map(b => `<th>${gbp(b)}</th>`).join("")}</tr></thead><tbody>${
      g.npv.map((row, i) => `<tr><td class="l"><b>${pctPlain(g.takeups[i], 0)}</b></td>${row.map(v => `<td style="background:${colour(v)}">${fmt(v)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
    table($("#splitTable"), ["£m", "Openreach capex", "Build", "Connections", "Residual (derived)", "Capex ÷ premises built"],
      M.fttp.capex_split.map(r => ({ cells: [PERIOD[r.period], fmt(r.openreach_capex), fmt(r.build), fmt(r.connections), fmt(r.other_residual), gbp(r.naive_capex_per_premise_built)] })));
  }

  function forecast() {
    const sc = $("#fcScen"); sc.innerHTML = ["bear", "base", "bull"].map(s => `<button data-s="${s}" class="${s === "base" ? "on" : ""}">${s}</button>`).join("");
    const draw = name => {
      sc.querySelectorAll("button").forEach(b => b.classList.toggle("on", b.dataset.s === name));
      const F = M.forecast[name].years, yrs = F.map(y => y.year);
      lines($("#fcChart"), [["bear", css("--s2")], ["base", css("--s1")], ["bull", css("--s3")]].map(([n, c]) => ({ name: n, color: c, bold: n === name, values: M.forecast[n].years.map(y => y.normalised_fcf) })),
        yrs, { ref: { value: 3000, label: "c.£3.0bn by end of decade (BT outlook)" }, f: v => gbp(v) + "m" });
      const line = (l, k, f = fmt, cls = "") => ({ cls, cells: [l, ...F.map(y => f(typeof k === "function" ? k(y) : y[k]))] });
      const rows = [
        line("Consumer revenue", y => y.revenue_by_unit.Consumer), line("Business revenue", y => y.revenue_by_unit.Business), line("Openreach revenue", y => y.revenue_by_unit.Openreach),
        line("Other revenue", y => y.revenue_by_unit.Other), line("Eliminations", y => y.revenue_by_unit.Eliminations), line("Adjusted revenue", "adj_revenue", fmt, "total"),
        line("Adjusted EBITDA", "adj_ebitda", fmt, "total"), line("Openreach capex", "openreach_capex"), line("Other capex", "non_openreach_capex"), line("Capex (excl. spectrum)", "capex", fmt, "total"),
        line("Interest, leases, tax", y => -(y.interest + y.leases + y.tax)), line("Working capital & other", "wc_other"), line("Normalised FCF", "normalised_fcf", fmt, "total"),
        line("Capex intensity", "capex_intensity", pctPlain), line("Premises passed (m)", "premises_passed_m", v => v.toFixed(1)), line("FTTP connections (m)", "connections_m", v => v.toFixed(1)), line("Take-up", "takeup", pctPlain)];
      table($("#fcTable"), ["£m", ...yrs], rows, { cls: r => r.cls });
      const g = Object.fromEntries(M.guidance.filter(r => r.issued === "2026-11-05").map(r => [r.metric, r]));
      const fy26capex = M.units.FY26.capex.find(r => r.line === "Group").value;
      const checks = [["adj_revenue", F[0].adj_revenue], ["adj_ebitda", F[0].adj_ebitda], ["capex", F[0].capex], ["normalised_fcf", F[0].normalised_fcf]].map(([k, v]) => {
        const lo = g[k].low - (g[k].low === g[k].high ? 100 : 0), hi = g[k].high + (g[k].low === g[k].high ? 100 : 0), ok = v >= lo && v <= hi;
        return { cells: [`FY27E ${LABEL[k]}`, gbp(v) + "m", `${fmt(g[k].low)}${g[k].low === g[k].high ? "" : "–" + fmt(g[k].high)}`.replace(/^/, g[k].low === g[k].high ? "c." : ""), `<span class="pill ${ok ? "pass" : "warn"}">${ok ? "Inside" : "Outside"}</span>`] }; });
      const c29 = F[2].capex, ok29 = c29 < fy26capex - 1000;
      checks.push({ cells: ["FY29E capex vs FY26 − £1bn", gbp(c29) + "m", "< " + fmt(fy26capex - 1000), `<span class="pill ${ok29 ? "pass" : "warn"}">${ok29 ? "Meets" : "Misses"}</span>`] });
      table($("#fcChecks"), ["Test", "Forecast", "BT outlook", ""], checks);
    };
    sc.addEventListener("click", e => e.target.dataset.s && draw(e.target.dataset.s));
    draw("base");
  }

  function controlsPanel() {
    const s = M.controls_summary;
    $("#ctlKpis").innerHTML = [[s.pass, "Pass", "pass"], [s.warn, "Flag for commentary", "warn"], [s.fail, "Fail", "fail"], [M.facts.length, "Facts traced to a page", ""]]
      .map(([v, l]) => `<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div></div>`).join("");
    table($("#ctlTable"), ["Check", "Status", "Area", "Result", "What it catches"], M.controls.map(c => ({ cells: [`<b>${c.id}</b> ${esc(c.check)}`, `<span class="pill ${c.status}">${c.status === "warn" ? "FLAG" : c.status.toUpperCase()}</span>`, esc(c.area), esc(c.detail), esc(c.catches)] })), { left: [2, 3, 4] });
  }

  function sources() {
    table($("#srcTable"), ["Id", "Document", "Published", "How read"], M.sources.map(s => ({ cells: [s.source_id, `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.document)}</a>`, s.published, esc(s.how_read)] })), { left: [1] });
    const draw = q => {
      q = (q || "").toLowerCase();
      const rows = M.facts.filter(f => !q || Object.values(f).join(" ").toLowerCase().includes(q));
      table($("#factTable"), ["Period", "Basis", "Unit", "Metric", "Value", "UoM", "Source", "Page", "Note"],
        rows.map(f => ({ cells: [f.period, f.basis, f.unit, f.metric, fmt(f.value, f.uom === "gbp_m" ? 0 : 1), f.uom, f.source_id, f.page, esc(f.note)] })), { left: [1, 2, 3, 8] });
    };
    $("#factSearch").addEventListener("input", e => draw(e.target.value));
    draw("");
  }

  function tabs() {
    $("#tabs").addEventListener("click", e => {
      const t = e.target.dataset.tab; if (!t) return;
      document.querySelectorAll("#tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.tab === t));
      document.querySelectorAll(".panel").forEach(p => p.classList.toggle("active", p.dataset.panel === t));
      history.replaceState(null, "", "#" + t);
    });
    const h = location.hash.slice(1); if (h) { const b = document.querySelector(`#tabs button[data-tab="${h}"]`); b && b.click(); }
  }

  async function init() {
    M = window.__MODEL__ || await (await fetch("data/model.json")).json();
    $("#meta").innerHTML = `Controls: <b>${M.controls_summary.pass} pass</b> · ${M.controls_summary.warn} flag · ${M.controls_summary.fail} fail<br>Model built ${M.generated}`;
    overview(); variance(); cash(); rebase(); fttp(); forecast(); controlsPanel(); sources(); tabs();
    $("#varMetric").addEventListener("change", variance); $("#varPeriod").addEventListener("change", variance);
  }
  init().catch(err => { $("#app").innerHTML = `<div class="card">Could not load the model: ${esc(err.message)}. Run <code>python build.py</code> first.</div>`; });
})();
