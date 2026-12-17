"""Controls tab: reconciliation and data-quality checks. Green / amber / red."""
from __future__ import annotations

from . import analysis
from .data import FINANCIAL_METRICS, UNITS_CONTINUING, UNITS_OLD, Dataset

PERIODS = [("FY25", "old"), ("FY26", "old"), ("H1FY26", "continuing"), ("H1FY27", "continuing")]


def _check(cid, area, name, status, detail, catches):
    return {"id": cid, "area": area, "check": name, "status": status, "detail": detail, "catches": catches}


def run(ds: Dataset, forecast_base: dict) -> list[dict]:
    tol = ds.assumptions["controls"]["tolerance_gbp_m"]
    out = []
    n = 0

    # 1-3: units + Other + eliminations tie to group
    for metric in ("adj_revenue", "adj_ebitda", "normalised_fcf"):
        diffs = []
        for p, b in PERIODS:
            units = UNITS_OLD if b == "old" else UNITS_CONTINUING
            parts = sum(ds.get(p, u, metric, b) for u in units)
            for extra in ("Other", "Eliminations"):
                if ds.has(p, extra, metric, b):
                    parts += ds.get(p, extra, metric, b)
            diffs.append((p, ds.get(p, "Group", metric, b) - parts))
        worst = max(abs(d) for _, d in diffs)
        n += 1
        out.append(_check(f"C{n:02d}", "Reconciliation", f"{metric}: units + Other + eliminations = group",
                          "pass" if worst <= tol else "fail",
                          "; ".join(f"{p}: diff {d:+.0f}" for p, d in diffs),
                          "A unit typed wrong, or a 'totals = sum of units' check that forgets intra-group trading"))

    # 4: capex residual is disclosed and small
    res = []
    for p, b in PERIODS:
        rows = analysis.unit_rows(ds, p, b, "capex")
        derived = [r for r in rows if r["kind"] == "derived"]
        val = derived[0]["value"] if derived else 0.0
        res.append((p, val, val / ds.get(p, "Group", "capex", b)))
    worst = max(abs(s) for _, _, s in res)
    n += 1
    out.append(_check(f"C{n:02d}", "Reconciliation", "Capex: undisclosed Other line is shown, not hidden, and under 2% of group",
                      "pass" if worst < 0.02 else "warn",
                      "; ".join(f"{p}: £{v:.0f}m ({s:.1%})" for p, v, s in res),
                      "A unit capex figure taken from the wrong table (e.g. incl. spectrum)"))

    # 5: traceability
    n += 1
    missing = ds.facts[(ds.facts.source_id.isna()) | (ds.facts.page.isna())]
    out.append(_check(f"C{n:02d}", "Traceability", "Every reported figure has a source document and page",
                      "pass" if missing.empty else "fail", f"{len(ds.facts)} facts, {len(missing)} without a page",
                      "A number nobody can tie back to BT's release"))

    # 6: basis consistency
    n += 1
    mixed = ds.facts[ds.facts.period.str.startswith("H1") & (ds.facts.basis == "old")]
    out.append(_check(f"C{n:02d}", "Consistency", "H1 figures are on the continuing (re-presented) basis only",
                      "pass" if mixed.empty else "fail", f"{len(mixed)} H1 rows on the old basis",
                      "Comparing an old-basis H1 FY26 (with International) to continuing H1 FY27"))

    # 7: signs
    n += 1
    fin = ds.facts[ds.facts.metric.isin(["adj_revenue", "capex"]) & ds.facts.unit.isin(UNITS_OLD + ["Group"])]
    bad = fin[fin.value <= 0]
    elim = ds.facts[(ds.facts.unit == "Eliminations")]
    bad_elim = elim[elim.value >= 0]
    out.append(_check(f"C{n:02d}", "Data quality", "Signs: revenue and capex positive, eliminations negative",
                      "pass" if bad.empty and bad_elim.empty else "fail",
                      f"{len(bad)} non-positive revenue/capex rows, {len(bad_elim)} non-negative elimination rows",
                      "A capex outflow keyed as a negative number"))

    # 8: take-up
    n += 1
    tl = ds.assumptions["controls"]["takeup_tolerance_pct"]
    kp = analysis.fttp_kpis(ds)
    worst = max(abs(k["takeup_derived"] * 100 - k["takeup_reported_pct"]) for k in kp)
    out.append(_check(f"C{n:02d}", "KPIs", "FTTP take-up = connections / premises passed (vs reported %)",
                      "pass" if worst <= tl + 0.5 else "warn",
                      "; ".join(f"{k['period']}: {k['takeup_derived']:.1%} derived vs {k['takeup_reported_pct']:.0f}% reported" for k in kp),
                      "A premises or connections figure from the wrong date"))

    # 9: H1 nFCF built from cash items
    n += 1
    fb = analysis.h1_fcf_bridge(ds)
    others = {p: v["parts"]["other"] for p, v in fb["build"].items()}
    worst = max(abs(v) for v in others.values())
    out.append(_check(f"C{n:02d}", "Cash", "H1 normalised FCF rebuilt from the cash flow statement",
                      "pass" if worst <= 50 else "warn",
                      "; ".join(f"{p}: unexplained £{v:+.0f}m" for p, v in others.items()),
                      "Pension deficit payments counted inside normalised FCF (BT defines nFCF before them)"))

    # 10: FY26 EBITDA to nFCF residual
    n += 1
    steps = analysis.fy26_ebitda_to_fcf(ds)
    other = [s for s in steps if s["label"].startswith("Working capital")][0]["value"]
    share = abs(other) / ds.get("FY26", "Group", "adj_ebitda", "old")
    out.append(_check(f"C{n:02d}", "Cash", "FY26 EBITDA-to-nFCF residual (working capital & other) is under 5% of EBITDA",
                      "pass" if share < 0.05 else "warn", f"Residual £{other:+.0f}m = {share:.1%} of EBITDA",
                      "A missing cash line (e.g. spectrum, leases) in the FCF bridge"))

    # 11: re-presentation explained
    n += 1
    rp = analysis.representation(ds)
    rev = [r for r in rp["rows"] if r["metric"] == "adj_revenue"][0]
    rt = ds.assumptions["controls"]["rebase_tolerance_gbp_m"]
    out.append(_check(f"C{n:02d}", "Re-presentation", "May-to-Nov FY27 revenue guidance change is explained by International",
                      "pass" if abs(rev["unexplained_after_mapping"]) <= rt else "warn",
                      f"Naive change £{rev['naive_change_mid']:+.0f}m; International FY27 run-rate £{-rev['international_proxy']:.0f}m; unexplained £{rev['unexplained_after_mapping']:+.0f}m",
                      "Reporting a £1.9bn 'guidance cut' that is really a change of basis"))

    # 12-15: forecast vs guidance
    fy27 = forecast_base["years"][0]
    for metric in FINANCIAL_METRICS:
        lo, hi = ds.guidance_range("2026-11-05", metric)
        if lo == hi:
            lo, hi = lo - 100, hi + 100
        v = fy27[metric]
        n += 1
        out.append(_check(f"C{n:02d}", "Forecast flag", f"FY27E {metric} sits inside BT's Nov 2026 guidance range",
                          "pass" if lo <= v <= hi else "warn",
                          f"FY27E £{v:,.0f}m vs £{lo:,.0f}m to £{hi:,.0f}m",
                          "A forecast that drifts from what management has told the market"))

    # 16: mid-term capex promise
    fy26_capex = ds.get("FY26", "Group", "capex", "old")
    fy29 = forecast_base["years"][-1]["capex"]
    n += 1
    out.append(_check(f"C{n:02d}", "Forecast flag", "FY29E capex is over £1bn below FY26 (BT's mid-term outlook)",
                      "pass" if fy29 < fy26_capex - 1000 else "warn",
                      f"FY29E £{fy29:,.0f}m vs FY26 £{fy26_capex:,.0f}m (gap £{fy26_capex - fy29:,.0f}m)",
                      "A build plan that breaks the capex promise"))

    # 17: guidance table integrity
    n += 1
    bad = ds.guidance[ds.guidance.low > ds.guidance.high]
    out.append(_check(f"C{n:02d}", "Data quality", "Guidance ranges: low <= high", "pass" if bad.empty else "fail",
                      f"{len(ds.guidance)} guidance rows", "Low and high keyed the wrong way round"))
    return out


def summary(checks: list[dict]) -> dict:
    return {s: sum(1 for c in checks if c["status"] == s) for s in ("pass", "warn", "fail")}
