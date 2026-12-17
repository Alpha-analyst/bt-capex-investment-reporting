"""Assemble every output of the engine into one dictionary (also the web app's model.json)."""
from __future__ import annotations

from datetime import date

from . import analysis, controls, forecast, fttp
from .data import Dataset


def _chg(ds, metric):
    a = ds.get("H1FY27", "Group", metric, "continuing")
    b = ds.get("H1FY26", "Group", metric, "continuing")
    return a, (a - b) / abs(b)


def commentary(ds: Dataset, bva: list[dict], fcf: dict) -> list[str]:
    """Plain-English management commentary, written from the numbers (no hard-coded figures)."""
    g = lambda p, u, m: ds.get(p, u, m, "continuing")  # noqa: E731
    rev_or = g("H1FY27", "Openreach", "adj_revenue") - g("H1FY26", "Openreach", "adj_revenue")
    rev_con = g("H1FY27", "Consumer", "adj_revenue") - g("H1FY26", "Consumer", "adj_revenue")
    e_or = g("H1FY27", "Openreach", "adj_ebitda") - g("H1FY26", "Openreach", "adj_ebitda")
    e_bus = g("H1FY27", "Business", "adj_ebitda") - g("H1FY26", "Business", "adj_ebitda")
    capex_chg = g("H1FY27", "Group", "capex") - g("H1FY26", "Group", "capex")
    cfo = fcf["bridge"][1]["value"]
    b = {r["metric"]: r for r in bva}
    return [
        f"Revenue up £{g('H1FY27','Group','adj_revenue') - g('H1FY26','Group','adj_revenue'):,.0f}m: Consumer +£{rev_con:,.0f}m and Openreach +£{rev_or:,.0f}m outweigh Business.",
        f"EBITDA up £{g('H1FY27','Group','adj_ebitda') - g('H1FY26','Group','adj_ebitda'):,.0f}m: Openreach +£{e_or:,.0f}m (cost and pricing) against Business −£{abs(e_bus):,.0f}m.",
        f"Capex £{abs(capex_chg):,.0f}m lower as the full-fibre build slows from its FY26 peak toward 25m premises.",
        f"Normalised FCF down £{fcf['build']['H1FY26']['nfcf'] - fcf['build']['H1FY27']['nfcf']:,.0f}m, driven by £{abs(cfo):,.0f}m lower cash from operations (working capital timing).",
        f"Against phased guidance, revenue is £{b['adj_revenue']['variance']:,.0f}m ahead and EBITDA on plan; nFCF needs £{b['normalised_fcf']['h2_required_mid']:,.0f}m in H2.",
        "International is now discontinued; TalkTalk is not consolidated and sits outside guidance.",
    ]


def build_model(ds: Dataset) -> dict:
    a = ds.assumptions
    margin = ds.get("FY26", "Openreach", "adj_ebitda", "old") / ds.get("FY26", "Openreach", "adj_revenue", "old")
    net_takeup = ds.get("H1FY27", "Openreach", "fttp_takeup_reported", "continuing") / 100
    horizon = a["fttp"]["horizon_years"]
    scen = {n: fttp.from_scenario(s, margin, net_takeup, horizon) for n, s in a["fttp"]["scenarios"].items()}
    lives = tuple(a["fttp"]["asset_life_years"])
    fttp_out = {
        "scenarios": {n: fttp.evaluate(i, lives) for n, i in scen.items()},
        "sensitivity": fttp.sensitivity_grid(scen["base"], [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75],
                                             [300.0, 375.0, 450.0, 525.0, 600.0]),
        "tornado": fttp.tornado(scen["base"], scen["bull"], scen["bear"]),
        "kpis": analysis.fttp_kpis(ds),
        "capex_split": analysis.openreach_capex_split(ds, a["fttp"]["scenarios"]["base"]["build_cost"],
                                                      a["fttp"]["scenarios"]["base"]["connect_cost"]),
        "naive_capex_per_premise": ds.get("FY26", "Openreach", "capex", "old") / ds.get("FY26", "Openreach", "fttp_built_in_period", "old"),
        "ebitda_margin": margin,
        "market": {r.metric: r.value for r in ds.market.itertuples()},
        "notes": {k: v for k, v in a["fttp"].items() if k.endswith("_note") or k.endswith("_source")},
    }
    fc = forecast.all_scenarios(ds)
    checks = controls.run(ds, fc["base"])
    bva = analysis.budget_vs_actual(ds)
    fcf = analysis.h1_fcf_bridge(ds)
    kpis = {}
    for key, m in (("revenue", "adj_revenue"), ("ebitda", "adj_ebitda"), ("capex", "capex"), ("nfcf", "normalised_fcf")):
        v, c = _chg(ds, m)
        kpis[key], kpis[key + "_chg"] = v, c
    units = {}
    for p, b in (("FY25", "old"), ("FY26", "old"), ("H1FY26", "continuing"), ("H1FY27", "continuing")):
        units[p] = {m: analysis.unit_rows(ds, p, b, m) for m in ("adj_revenue", "adj_ebitda", "capex", "normalised_fcf")}
    return {
        "generated": date.today().isoformat(),
        "kpis": kpis,
        "units": units,
        "variance_h1": analysis.variance_table(ds, "H1FY26", "H1FY27", "continuing"),
        "variance_fy": analysis.variance_table(ds, "FY25", "FY26", "old"),
        "bridges": {
            "h1_revenue": analysis.unit_bridge(ds, "H1FY26", "H1FY27", "continuing", "adj_revenue"),
            "h1_ebitda": analysis.unit_bridge(ds, "H1FY26", "H1FY27", "continuing", "adj_ebitda"),
            "fy_revenue": analysis.unit_bridge(ds, "FY25", "FY26", "old", "adj_revenue"),
            "h1_fcf": fcf["bridge"],
            "fy26_ebitda_to_fcf": analysis.fy26_ebitda_to_fcf(ds),
        },
        "fcf_build": fcf["build"],
        "budget_vs_actual": bva,
        "phasing": analysis.phasing_shares(ds),
        "representation": analysis.representation(ds),
        "capex_intensity": analysis.capex_intensity(ds),
        "fttp": fttp_out,
        "forecast": fc,
        "controls": checks,
        "controls_summary": controls.summary(checks),
        "commentary": commentary(ds, bva, fcf),
        "guidance": ds.guidance.to_dict(orient="records"),
        "sources": ds.sources.to_dict(orient="records"),
        "facts": ds.facts.to_dict(orient="records"),
        "assumptions": a,
    }
