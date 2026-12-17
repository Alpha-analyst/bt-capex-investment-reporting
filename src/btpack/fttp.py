"""Full-fibre (FTTP) return per premise passed.

One premise is built in year 0. Take-up follows a saturating curve
    takeup(t) = terminal * (1 - exp(-k t))
with k calibrated so a cohort aged `calibration_age` years sits at today's
network-average take-up (41% at H1 FY27). Each connected line earns the
incremental share of the wholesale rental at Openreach's EBITDA margin, plus an
opex saving from retiring copper. Connections cost money when take-up rises.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace

DRIVERS = ["build_cost", "connect_cost", "wholesale_arpu", "incremental_share", "opex_saving",
           "terminal_takeup", "discount_rate"]
DRIVER_LABELS = {
    "build_cost": "Build cost per premise (£)",
    "connect_cost": "Connection cost (£)",
    "wholesale_arpu": "Wholesale ARPU (£/month)",
    "incremental_share": "Incremental revenue share",
    "opex_saving": "Opex saving per line (£/yr)",
    "terminal_takeup": "Terminal take-up",
    "discount_rate": "Discount rate",
}


@dataclass(frozen=True)
class FttpInputs:
    build_cost: float
    connect_cost: float
    wholesale_arpu: float
    incremental_share: float
    opex_saving: float
    terminal_takeup: float
    discount_rate: float
    ebitda_margin: float = 0.683
    network_takeup: float = 0.41
    calibration_age: float = 3.0
    horizon_years: int = 25

    @property
    def k(self) -> float:
        ratio = min(self.network_takeup / self.terminal_takeup, 0.999)
        return -math.log(1 - ratio) / self.calibration_age


def takeup(inp: FttpInputs, t: int) -> float:
    if t <= 0:
        return 0.0
    return inp.terminal_takeup * (1 - math.exp(-inp.k * t))


def cash_flows(inp: FttpInputs) -> list[dict]:
    rows = [{"year": 0, "takeup": 0.0, "margin": 0.0, "connect": 0.0, "build": -inp.build_cost,
             "cash": -inp.build_cost}]
    per_line = inp.wholesale_arpu * 12 * inp.incremental_share * inp.ebitda_margin + inp.opex_saving
    for t in range(1, inp.horizon_years + 1):
        u, u_prev = takeup(inp, t), takeup(inp, t - 1)
        margin = u * per_line
        connect = -(u - u_prev) * inp.connect_cost
        rows.append({"year": t, "takeup": u, "margin": margin, "connect": connect, "build": 0.0,
                     "cash": margin + connect})
    return rows


def npv(rate: float, flows: list[float]) -> float:
    return sum(cf / (1 + rate) ** t for t, cf in enumerate(flows))


def irr(flows: list[float]) -> float | None:
    lo, hi = -0.99, 1.0
    f_lo, f_hi = npv(lo, flows), npv(hi, flows)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid, flows)
        if abs(f_mid) < 1e-9:
            break
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def payback(flows: list[float], rate: float = 0.0) -> float | None:
    cum = 0.0
    for t, cf in enumerate(flows):
        disc = cf / (1 + rate) ** t
        if cum + disc >= 0 and t > 0:
            return t - 1 + (-cum / disc if disc else 0)
        cum += disc
    return None


def evaluate(inp: FttpInputs, lives: tuple[int, ...] = (20, 25, 30)) -> dict:
    rows = cash_flows(inp)
    flows = [r["cash"] for r in rows]
    mature = rows[-1]
    return {
        "inputs": asdict(inp),
        "k": inp.k,
        "npv_per_premise": npv(inp.discount_rate, flows),
        "irr": irr(flows),
        "payback_years": payback(flows),
        "discounted_payback_years": payback(flows, inp.discount_rate),
        "upfront_cost_at_terminal_takeup": inp.build_cost + inp.terminal_takeup * inp.connect_cost,
        "mature_annual_margin_per_premise": mature["margin"],
        "depreciation_per_premise": {str(n): inp.build_cost / n for n in lives},
        "cash_flows": rows,
    }


def from_scenario(scn: dict, margin: float, network_takeup: float, horizon: int) -> FttpInputs:
    return FttpInputs(**{k: float(scn[k]) for k in DRIVERS}, ebitda_margin=margin,
                      network_takeup=network_takeup, horizon_years=horizon)


def sensitivity_grid(base: FttpInputs, takeups: list[float], build_costs: list[float]) -> dict:
    grid = []
    for tk in takeups:
        row = []
        for bc in build_costs:
            i = replace(base, terminal_takeup=tk, build_cost=bc)
            row.append(npv(i.discount_rate, [r["cash"] for r in cash_flows(i)]))
        grid.append(row)
    return {"takeups": takeups, "build_costs": build_costs, "npv": grid}


def tornado(base: FttpInputs, bull: FttpInputs, bear: FttpInputs) -> list[dict]:
    base_npv = npv(base.discount_rate, [r["cash"] for r in cash_flows(base)])
    out = []
    for d in DRIVERS:
        lo_inp = replace(base, **{d: getattr(bear, d)})
        hi_inp = replace(base, **{d: getattr(bull, d)})
        lo = npv(lo_inp.discount_rate, [r["cash"] for r in cash_flows(lo_inp)])
        hi = npv(hi_inp.discount_rate, [r["cash"] for r in cash_flows(hi_inp)])
        out.append({"driver": d, "label": DRIVER_LABELS[d], "bear_value": getattr(bear, d),
                    "bull_value": getattr(bull, d), "npv_bear": lo, "npv_bull": hi,
                    "swing": abs(hi - lo)})
    out.sort(key=lambda r: r["swing"], reverse=True)
    return [dict(r, base_npv=base_npv) for r in out]
