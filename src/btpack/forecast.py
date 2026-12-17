"""Three-year driver forecast, FY27E to FY29E, continuing operations, excluding TalkTalk.

FY27E = H1 FY27 actual + an H2 estimate (H1 run-rate for revenue and EBITDA,
a build-driven Openreach capex line). FY28E and FY29E roll forward from
FY27E with unit growth rates, an Openreach margin step and a build-driven
Openreach capex line. Cash items below EBITDA are annualised from H1 FY27.
"""
from __future__ import annotations

from .data import Dataset

YEARS = ["FY27E", "FY28E", "FY29E"]


def run(ds: Dataset, scenario: str = "base") -> dict:
    a = ds.assumptions
    f = a["forecast"]
    s = f["scenarios"][scenario]
    fx = a["fttp"]["scenarios"][scenario]
    bc0, cc = float(fx["build_cost"]), float(fx["connect_cost"])
    H1, B = "H1FY27", "continuing"
    g = {"Consumer": s["consumer_growth"], "Business": s["business_growth"], "Openreach": s["openreach_growth"]}

    rev_h1 = {u: ds.get(H1, u, "adj_revenue", B) for u in ("Consumer", "Business", "Openreach", "Other")}
    elim_ratio = ds.get(H1, "Eliminations", "adj_revenue", B) / rev_h1["Openreach"]
    margin_h1 = {u: ds.get(H1, u, "adj_ebitda", B) / rev_h1[u] for u in ("Consumer", "Business", "Openreach")}
    other_ebitda_h1 = ds.get(H1, "Other", "adj_ebitda", B)

    # Openreach capex split in H1 FY27 at this scenario's unit costs
    or_capex_h1 = ds.get(H1, "Openreach", "capex", B)
    built_h1 = ds.get(H1, "Openreach", "fttp_built_in_period", B)
    adds_h1 = ds.get(H1, "Openreach", "fttp_net_adds", B)
    residual_h1 = or_capex_h1 - built_h1 * bc0 - adds_h1 * cc
    non_or_capex_h1 = ds.get(H1, "Group", "capex", B) - or_capex_h1

    passed_now = ds.get(H1, "Openreach", "fttp_premises_passed", B)
    conns_now = ds.get(H1, "Openreach", "fttp_connections", B)
    cash_h1 = {k: ds.get(H1, "Group", k, B) for k in ("interest_paid", "lease_payments", "tax_paid")}

    out = []
    prev_rev = None
    prev_non_or_capex = None
    passed_prev, conns = passed_now, conns_now
    for i, yr in enumerate(YEARS):
        key = yr[:-1]
        if i == 0:
            rev = {u: rev_h1[u] * 2 for u in rev_h1}  # H2 = H1 run-rate; half-year is largely booked
            margins = dict(margin_h1)
            other_ebitda = other_ebitda_h1 * 2
            h2_build = f["premises_passed_end"][key] - passed_now
            h2_adds = f["h2_connection_net_adds_fy27"]
            or_capex = or_capex_h1 + h2_build * bc0 + h2_adds * cc + residual_h1
            non_or_capex = non_or_capex_h1 * 2
            conns = conns_now + h2_adds
            build_m = ds.get("H1FY27", "Openreach", "fttp_built_in_period", B) + h2_build
        else:
            rev = {u: prev_rev[u] * (1 + g.get(u, 0)) for u in prev_rev}
            margins = {u: m + (s["openreach_margin_step"] if u == "Openreach" else 0) for u, m in margins.items()}
            bc = bc0 * (1 + s["build_cost_inflation"]) ** i
            build_m = f["premises_passed_end"][key] - passed_prev
            adds = f["connection_net_adds"][key]
            or_capex = build_m * bc + adds * cc + residual_h1 * 2
            non_or_capex = prev_non_or_capex * (1 + f["non_openreach_capex_change"])
            conns = conns + adds
        elims = elim_ratio * rev["Openreach"]
        group_rev = sum(rev.values()) + elims
        ebitda_units = {u: rev[u] * margins[u] for u in margins}
        group_ebitda = sum(ebitda_units.values()) + other_ebitda
        capex = or_capex + non_or_capex
        interest, leases, tax = (cash_h1[k] * 2 for k in ("interest_paid", "lease_payments", "tax_paid"))
        wc = s["wc_other"][i]
        nfcf = group_ebitda - capex - interest - leases - tax + wc
        passed = f["premises_passed_end"][key]
        out.append({
            "year": yr,
            "revenue_by_unit": {**{u: round(v, 1) for u, v in rev.items()}, "Eliminations": round(elims, 1)},
            "adj_revenue": round(group_rev, 1),
            "ebitda_by_unit": {u: round(v, 1) for u, v in ebitda_units.items()},
            "adj_ebitda": round(group_ebitda, 1),
            "openreach_capex": round(or_capex, 1),
            "non_openreach_capex": round(non_or_capex, 1),
            "capex": round(capex, 1),
            "interest": interest, "leases": leases, "tax": tax, "wc_other": wc,
            "normalised_fcf": round(nfcf, 1),
            "capex_intensity": capex / group_rev,
            "premises_passed_m": passed, "built_m": round(build_m, 2),
            "connections_m": round(conns, 2), "takeup": conns / passed,
        })
        prev_rev, prev_non_or_capex, passed_prev = rev, non_or_capex, passed
    return {"scenario": scenario, "years": out, "residual_openreach_capex_h1": round(residual_h1, 1),
            "excludes": "TalkTalk (not consolidated; c.£400m FY27 cash impact per BT)"}


def all_scenarios(ds: Dataset) -> dict:
    return {s: run(ds, s) for s in ds.assumptions["forecast"]["scenarios"]}
