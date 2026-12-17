// FTTP return per premise. Mirrors src/btpack/fttp.py exactly (tests/test_web_js.py checks it).
(function (root) {
  function k(inp) {
    const ratio = Math.min(inp.network_takeup / inp.terminal_takeup, 0.999);
    return -Math.log(1 - ratio) / inp.calibration_age;
  }
  function takeup(inp, t) {
    if (t <= 0) return 0;
    return inp.terminal_takeup * (1 - Math.exp(-k(inp) * t));
  }
  function cashFlows(inp) {
    const rows = [{ year: 0, takeup: 0, margin: 0, connect: 0, build: -inp.build_cost, cash: -inp.build_cost }];
    const perLine = inp.wholesale_arpu * 12 * inp.incremental_share * inp.ebitda_margin + inp.opex_saving;
    for (let t = 1; t <= inp.horizon_years; t++) {
      const u = takeup(inp, t), up = takeup(inp, t - 1);
      const margin = u * perLine, connect = -(u - up) * inp.connect_cost;
      rows.push({ year: t, takeup: u, margin, connect, build: 0, cash: margin + connect });
    }
    return rows;
  }
  function npv(rate, flows) { return flows.reduce((s, cf, t) => s + cf / Math.pow(1 + rate, t), 0); }
  function irr(flows) {
    let lo = -0.99, hi = 1.0, flo = npv(lo, flows), fhi = npv(hi, flows);
    if (flo * fhi > 0) return null;
    for (let i = 0; i < 200; i++) {
      const mid = (lo + hi) / 2, fm = npv(mid, flows);
      if (Math.abs(fm) < 1e-9) break;
      if (flo * fm < 0) { hi = mid; fhi = fm; } else { lo = mid; flo = fm; }
    }
    return (lo + hi) / 2;
  }
  function payback(flows, rate) {
    rate = rate || 0; let cum = 0;
    for (let t = 0; t < flows.length; t++) {
      const d = flows[t] / Math.pow(1 + rate, t);
      if (cum + d >= 0 && t > 0) return t - 1 + (d ? -cum / d : 0);
      cum += d;
    }
    return null;
  }
  function evaluate(inp) {
    const rows = cashFlows(inp), flows = rows.map(r => r.cash);
    return { npv: npv(inp.discount_rate, flows), irr: irr(flows), payback: payback(flows),
             discounted_payback: payback(flows, inp.discount_rate), rows };
  }
  const api = { k, takeup, cashFlows, npv, irr, payback, evaluate };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.FTTP = api;
})(this);
