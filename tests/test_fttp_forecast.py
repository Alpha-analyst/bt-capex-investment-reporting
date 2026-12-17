import pytest

from btpack import data, forecast, fttp


@pytest.fixture(scope="module")
def ds():
    return data.load()


def base_inputs(**kw):
    d = dict(build_cost=450, connect_cost=400, wholesale_arpu=18, incremental_share=0.5, opex_saving=25,
             terminal_takeup=0.6, discount_rate=0.08)
    d.update(kw)
    return fttp.FttpInputs(**d)


def test_curve_hits_network_takeup_at_calibration_age():
    i = base_inputs()
    assert fttp.takeup(i, 3) == pytest.approx(0.41, abs=1e-9)


def test_npv_matches_hand_calculation():
    i = base_inputs(horizon_years=2)
    flows = [r["cash"] for r in fttp.cash_flows(i)]
    assert flows[0] == -450
    assert fttp.npv(0.08, flows) == pytest.approx(flows[0] + flows[1] / 1.08 + flows[2] / 1.08 ** 2)


def test_irr_gives_zero_npv():
    i = base_inputs(build_cost=300)
    flows = [r["cash"] for r in fttp.cash_flows(i)]
    r = fttp.irr(flows)
    assert fttp.npv(r, flows) == pytest.approx(0, abs=1e-6)


def test_npv_moves_the_right_way():
    lo = fttp.evaluate(base_inputs(build_cost=600))["npv_per_premise"]
    hi = fttp.evaluate(base_inputs(build_cost=300))["npv_per_premise"]
    assert hi > lo
    assert fttp.evaluate(base_inputs(terminal_takeup=0.7))["npv_per_premise"] > fttp.evaluate(base_inputs())["npv_per_premise"]


def test_forecast_scenarios_are_ordered(ds):
    fc = forecast.all_scenarios(ds)
    last = {s: v["years"][-1]["normalised_fcf"] for s, v in fc.items()}
    assert last["bear"] < last["base"] < last["bull"]


def test_fy27_revenue_and_ebitda_inside_guidance(ds):
    y = forecast.run(ds)["years"][0]
    assert 17100 <= y["adj_revenue"] <= 17600
    assert 8100 <= y["adj_ebitda"] <= 8200
