import pytest

from btpack import analysis, controls, data, forecast


@pytest.fixture(scope="module")
def ds():
    return data.load()


def test_facts_tie_to_group_totals(ds):
    for p, b in [("FY25", "old"), ("FY26", "old"), ("H1FY26", "continuing"), ("H1FY27", "continuing")]:
        for m in ("adj_revenue", "adj_ebitda", "normalised_fcf"):
            rows = analysis.unit_rows(ds, p, b, m)
            parts = sum(r["value"] for r in rows if r["line"] != "Group")
            assert parts == pytest.approx(ds.get(p, "Group", m, b), abs=1)


def test_capex_gap_is_shown_as_derived_line(ds):
    rows = analysis.unit_rows(ds, "FY26", "old", "capex")
    derived = [r for r in rows if r["kind"] == "derived"]
    assert len(derived) == 1 and derived[0]["value"] == pytest.approx(63)


def test_no_control_fails(ds):
    checks = controls.run(ds, forecast.run(ds))
    assert not [c for c in checks if c["status"] == "fail"]
    assert len(checks) == 17


def test_duplicate_fact_is_rejected(ds, tmp_path):
    import shutil
    root = tmp_path / "proj"
    shutil.copytree(data.ROOT / "data", root / "data")
    shutil.copytree(data.ROOT / "config", root / "config")
    f = root / "data" / "raw" / "extracted_facts.csv"
    lines = f.read_text().splitlines()
    f.write_text("\n".join(lines + [lines[1]]) + "\n")
    with pytest.raises(data.DataError):
        data.load(root)


def test_h1_fcf_rebuilds_from_cash_flow(ds):
    b = analysis.h1_fcf_bridge(ds)
    assert b["build"]["H1FY27"]["parts"]["other"] == pytest.approx(0, abs=1)
    steps = b["bridge"]
    assert steps[0]["value"] + sum(s["value"] for s in steps[1:-1]) == pytest.approx(steps[-1]["value"], abs=1)


def test_representation_explains_revenue_rebase(ds):
    rev = [r for r in analysis.representation(ds)["rows"] if r["metric"] == "adj_revenue"][0]
    assert rev["naive_change_mid"] == -1900
    assert abs(rev["unexplained_after_mapping"]) < 150


def test_budget_phasing_uses_prior_year_share(ds):
    rows = {r["metric"]: r for r in analysis.budget_vs_actual(ds)}
    assert rows["adj_revenue"]["h1_share"] == pytest.approx(8696 / (19646 - 2114), rel=1e-4)
    assert rows["capex"]["favourable"] is False  # H1 capex ran ahead of phasing


def test_model_is_strict_json(ds):
    import json
    from btpack.model import build_model
    json.dumps(build_model(ds), default=float, allow_nan=False)
