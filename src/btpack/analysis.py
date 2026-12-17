"""Results-pack analysis: unit tables, variances, bridges, budget vs actual,
re-presentation mapping and benchmarks. All inputs come from the Dataset."""
from __future__ import annotations

from .data import FINANCIAL_METRICS, METRIC_LABELS, UNITS_CONTINUING, UNITS_OLD, Dataset

OLD = ("FY25", "FY26")
H1 = ("H1FY26", "H1FY27")


def _pct(new: float, old: float) -> float | None:
    if old == 0:
        return None
    return (new - old) / abs(old)


def unit_rows(ds: Dataset, period: str, basis: str, metric: str) -> list[dict]:
    """Units, then Other and eliminations, then group, for one period and metric.

    Capex has no disclosed Other line, so the gap to group is shown as a derived
    line, clearly labelled, instead of silently forcing the total."""
    units = UNITS_OLD if basis == "old" else UNITS_CONTINUING
    rows = [{"line": u, "value": ds.get(period, u, metric, basis), "kind": "reported"} for u in units]
    for extra in ("Other", "Eliminations"):
        if ds.has(period, extra, metric, basis):
            rows.append({"line": extra, "value": ds.get(period, extra, metric, basis), "kind": "reported"})
    group = ds.get(period, "Group", metric, basis)
    gap = group - sum(r["value"] for r in rows)
    if metric == "capex" and abs(gap) > 0.5:
        rows.append({"line": "Other / not disclosed (derived)", "value": round(gap, 1), "kind": "derived"})
    rows.append({"line": "Group", "value": group, "kind": "reported"})
    return rows


def variance_table(ds: Dataset, prior: str, current: str, basis: str) -> list[dict]:
    """Current vs prior period for every unit and metric."""
    out = []
    for metric in FINANCIAL_METRICS:
        prior_rows = {r["line"]: r for r in unit_rows(ds, prior, basis, metric)}
        for r in unit_rows(ds, current, basis, metric):
            p = prior_rows.get(r["line"])
            if p is None:
                continue
            out.append({
                "metric": metric,
                "metric_label": METRIC_LABELS[metric],
                "line": r["line"],
                "prior": p["value"],
                "current": r["value"],
                "change": round(r["value"] - p["value"], 1),
                "change_pct": _pct(r["value"], p["value"]),
                "kind": "derived" if "derived" in (r["kind"], p["kind"]) else "reported",
            })
    return out


def unit_bridge(ds: Dataset, prior: str, current: str, basis: str, metric: str) -> list[dict]:
    """Waterfall steps from prior group total to current group total, by unit."""
    start = ds.get(prior, "Group", metric, basis)
    end = ds.get(current, "Group", metric, basis)
    prior_rows = {r["line"]: r["value"] for r in unit_rows(ds, prior, basis, metric)}
    steps = [{"label": f"{prior}", "value": start, "type": "total"}]
    for r in unit_rows(ds, current, basis, metric):
        if r["line"] == "Group":
            continue
        delta = r["value"] - prior_rows.get(r["line"], 0.0)
        steps.append({"label": r["line"], "value": round(delta, 1), "type": "delta"})
    steps.append({"label": f"{current}", "value": end, "type": "total"})
    return steps


def h1_fcf_bridge(ds: Dataset) -> dict:
    """Normalised FCF built up from cash items, for both halves, plus a bridge.

    nFCF = cash from operations - cash capex - interest - leases - tax
           + pension deficit payments (added back: they sit below nFCF)
           + specific items (added back: excluded from nFCF) + other (derived)
    """
    items = ["cash_from_operations", "cash_capex", "interest_paid", "lease_payments",
             "tax_paid", "pension_deficit_payments", "specific_items_cash"]
    signs = {"cash_from_operations": 1, "cash_capex": -1, "interest_paid": -1, "lease_payments": -1,
             "tax_paid": -1, "pension_deficit_payments": 1, "specific_items_cash": 1}
    labels = {"cash_from_operations": "Cash from operations", "cash_capex": "Cash capex",
              "interest_paid": "Interest paid", "lease_payments": "Lease payments", "tax_paid": "Tax paid",
              "pension_deficit_payments": "Pension add-back",
              "specific_items_cash": "Specific items add-back", "other": "Other (derived)"}
    build = {}
    for period in H1:
        parts = {i: signs[i] * ds.get(period, "Group", i, "continuing") for i in items}
        nfcf = ds.get(period, "Group", "normalised_fcf", "continuing")
        parts["other"] = round(nfcf - sum(parts.values()), 1)
        build[period] = {"parts": parts, "nfcf": nfcf}
    steps = [{"label": "H1 FY26 nFCF", "value": build["H1FY26"]["nfcf"], "type": "total"}]
    for k in items + ["other"]:
        steps.append({"label": labels[k], "value": round(build["H1FY27"]["parts"][k] - build["H1FY26"]["parts"][k], 1),
                      "type": "delta"})
    steps.append({"label": "H1 FY27 nFCF", "value": build["H1FY27"]["nfcf"], "type": "total"})
    return {"build": build, "labels": labels, "bridge": steps}


def fy26_ebitda_to_fcf(ds: Dataset) -> list[dict]:
    """FY26 adjusted EBITDA to normalised FCF, then down to cash after pensions."""
    p, b = "FY26", "old"
    ebitda = ds.get(p, "Group", "adj_ebitda", b)
    capex = ds.get(p, "Group", "cash_capex", b)
    interest = ds.get(p, "Group", "interest_paid", b)
    leases = ds.get(p, "Group", "lease_payments", b)
    tax = ds.get(p, "Group", "tax_paid", b)
    nfcf = ds.get(p, "Group", "normalised_fcf", b)
    other = nfcf - (ebitda - capex - interest - leases - tax)
    pension = ds.get(p, "Group", "pension_deficit_payments", b)
    specific = ds.get(p, "Group", "specific_items_cash", b)
    return [
        {"label": "Adjusted EBITDA", "value": ebitda, "type": "total"},
        {"label": "Cash capex", "value": -capex, "type": "delta"},
        {"label": "Interest paid", "value": -interest, "type": "delta"},
        {"label": "Lease payments", "value": -leases, "type": "delta"},
        {"label": "Tax paid", "value": -tax, "type": "delta"},
        {"label": "Working capital & other (derived)", "value": round(other, 1), "type": "delta"},
        {"label": "Normalised FCF", "value": nfcf, "type": "total"},
        {"label": "Pension deficit payments", "value": -pension, "type": "delta"},
        {"label": "Specific items (cash)", "value": -specific, "type": "delta"},
        {"label": "FCF after pensions & specific items (derived)", "value": round(nfcf - pension - specific, 1), "type": "total"},
    ]


def phasing_shares(ds: Dataset) -> dict:
    """H1 share of the prior full year, on an approximate continuing basis (derived).

    FY26 continuing ~= FY26 old basis minus International. This ignores
    International's share of intra-group eliminations, so treat as approximate."""
    shares = {}
    for m in FINANCIAL_METRICS:
        fy_cont = ds.get("FY26", "Group", m, "old") - ds.get("FY26", "International", m, "old")
        shares[m] = {"fy26_continuing_approx": fy_cont,
                     "h1fy26": ds.get("H1FY26", "Group", m, "continuing"),
                     "share": ds.get("H1FY26", "Group", m, "continuing") / fy_cont}
    return shares


def budget_vs_actual(ds: Dataset) -> list[dict]:
    """H1 FY27 actual vs phased FY27 guidance midpoint (the 'budget')."""
    shares = phasing_shares(ds)
    out = []
    for m in FINANCIAL_METRICS:
        lo, hi = ds.guidance_range("2026-11-05", m)
        mid = (lo + hi) / 2
        h1_budget = mid * shares[m]["share"]
        actual = ds.get("H1FY27", "Group", m, "continuing")
        favourable_if_higher = m != "capex"
        var = actual - h1_budget
        fav = var >= 0 if favourable_if_higher else var <= 0
        out.append({
            "metric": m, "metric_label": METRIC_LABELS[m],
            "fy_guidance_low": lo, "fy_guidance_high": hi, "fy_budget_mid": mid,
            "h1_share": round(shares[m]["share"], 4), "h1_budget": round(h1_budget, 1),
            "h1_actual": actual, "variance": round(var, 1), "variance_pct": var / h1_budget,
            "favourable": fav,
            "h2_required_mid": round(mid - actual, 1),
            "h2_required_vs_h1": (mid - actual) / actual if actual else None,
        })
    return out


def representation(ds: Dataset) -> dict:
    """Map May 2026 FY27 guidance (old basis) to Nov 2026 guidance (continuing).

    A naive comparison shows a ~£1.9bn revenue 'miss'. The mapping explains it:
    International moved to discontinued operations (Verizon JV, June 2026)."""
    rows = []
    # Proxy for what International would have contributed in FY27: H1 FY27
    # discontinued figures annualised (derived). Capex and nFCF use FY26.
    proxies = {
        "adj_revenue": ds.get("H1FY27", "International", "adj_revenue", "discontinued") * 2,
        "adj_ebitda": ds.get("H1FY27", "International", "adj_ebitda", "discontinued") * 2,
        "capex": ds.get("FY26", "International", "capex", "old"),
        "normalised_fcf": ds.get("FY26", "International", "normalised_fcf", "old"),
        "adj_service_revenue": 0.0,  # UK service revenue never included International
    }
    for m in ["adj_revenue", "adj_service_revenue", "adj_ebitda", "capex", "normalised_fcf"]:
        lo_o, hi_o = ds.guidance_range("2026-05-21", m)
        lo_n, hi_n = ds.guidance_range("2026-11-05", m)
        mid_o, mid_n = (lo_o + hi_o) / 2, (lo_n + hi_n) / 2
        naive = mid_n - mid_o
        intl = -proxies[m]
        rows.append({"metric": m, "may_low": lo_o, "may_high": hi_o, "nov_low": lo_n, "nov_high": hi_n,
                     "naive_change_mid": naive, "international_proxy": intl,
                     "unexplained_after_mapping": round(naive - intl, 1)})
    mapping = [
        {"old_line": "Consumer", "new_line": "Consumer", "treatment": "Continuing; re-presented"},
        {"old_line": "Business", "new_line": "Business", "treatment": "Continuing; re-presented"},
        {"old_line": "Openreach", "new_line": "Openreach", "treatment": "Continuing; re-presented"},
        {"old_line": "International", "new_line": "Discontinued operation", "treatment": "Held separately after the June 2026 agreement to form a 50:50 JV with Verizon; excluded from FY27 guidance"},
        {"old_line": "Other", "new_line": "Other", "treatment": "Continuing"},
        {"old_line": "Intra-group eliminations", "new_line": "Intra-group eliminations", "treatment": "Re-presented without International trading"},
        {"old_line": "(none)", "new_line": "TalkTalk (not consolidated)", "treatment": "Bought 5 Oct 2026; held as a financial asset under a CMA pre-emptive action order; c.£400m FY27 cash impact; excluded from guidance"},
    ]
    return {"rows": rows, "mapping": mapping}


def capex_intensity(ds: Dataset) -> list[dict]:
    fy26 = ds.get("FY26", "Group", "capex", "old") / ds.get("FY26", "Group", "adj_revenue", "old")
    h1 = ds.get("H1FY27", "Group", "capex", "continuing") / ds.get("H1FY27", "Group", "adj_revenue", "continuing")
    lo, hi = ds.guidance_range("2026-11-05", "capex")
    rlo, rhi = ds.guidance_range("2026-11-05", "adj_revenue")
    g = ((lo + hi) / 2) / ((rlo + rhi) / 2)
    vmo2 = ds.market_value("vmo2_ytd_capex") / ds.market_value("vmo2_ytd_revenue")
    return [
        {"label": "BT FY26 (old basis)", "value": fy26},
        {"label": "BT H1 FY27 (continuing)", "value": h1},
        {"label": "BT FY27 guidance midpoint", "value": g},
        {"label": "Virgin Media O2 9M 2026", "value": vmo2},
    ]


def fttp_kpis(ds: Dataset) -> list[dict]:
    out = []
    for period, basis in (("FY26", "old"), ("H1FY27", "continuing")):
        passed = ds.get(period, "Openreach", "fttp_premises_passed", basis)
        conns = ds.get(period, "Openreach", "fttp_connections", basis)
        out.append({
            "period": period, "premises_passed_m": passed, "connections_m": conns,
            "built_in_period_m": ds.get(period, "Openreach", "fttp_built_in_period", basis),
            "net_adds_m": ds.get(period, "Openreach", "fttp_net_adds", basis),
            "takeup_derived": conns / passed,
            "takeup_reported_pct": ds.get(period, "Openreach", "fttp_takeup_reported", basis),
            "line_losses_k": ds.get(period, "Openreach", "broadband_line_losses", basis),
        })
    return out


def openreach_capex_split(ds: Dataset, build_cost: float, connect_cost: float) -> list[dict]:
    """Split Openreach capex into build, connections and the rest (derived residual)."""
    out = []
    for period, basis in (("FY26", "old"), ("H1FY27", "continuing")):
        capex = ds.get(period, "Openreach", "capex", basis)
        build = ds.get(period, "Openreach", "fttp_built_in_period", basis) * build_cost
        conn = ds.get(period, "Openreach", "fttp_net_adds", basis) * connect_cost
        out.append({"period": period, "openreach_capex": capex, "build": round(build, 1),
                    "connections": round(conn, 1), "other_residual": round(capex - build - conn, 1),
                    "naive_capex_per_premise_built": capex / ds.get(period, "Openreach", "fttp_built_in_period", basis)})
    return out
