"""The workbook's formulas must give the same answers as the Python engine.

Needs LibreOffice (soffice) to recalculate; skipped if it is not installed."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

from btpack import data, excel, forecast
from btpack.model import build_model

pytestmark = pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")


@pytest.fixture(scope="module")
def recalculated(tmp_path_factory):
    ds = data.load()
    out = tmp_path_factory.mktemp("xl")
    src = out / "model.xlsx"
    res = excel.build(ds, src)
    excel.add_register(res, build_model(ds)["controls"], src)
    calc = out / "calc"
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(calc), str(src)],
                   check=True, capture_output=True, timeout=180)
    return ds, load_workbook(calc / "model.xlsx", data_only=True)


def test_forecast_matches_python(recalculated):
    ds, wb = recalculated
    ws = wb["Forecast"]
    rows = {ws.cell(row=r, column=1).value: r for r in range(5, ws.max_row + 1)}
    py = forecast.run(ds, "base")["years"]
    for label, key in [("Adjusted revenue", "adj_revenue"), ("Adjusted EBITDA", "adj_ebitda"),
                       ("Capex (excl. spectrum)", "capex"), ("Normalised FCF", "normalised_fcf")]:
        for col, y in zip((3, 4, 5), py):
            assert ws.cell(row=rows[label], column=col).value == pytest.approx(y[key], abs=0.5)


def test_fttp_npv_matches_python(recalculated):
    ds, wb = recalculated
    py = build_model(ds)["fttp"]["scenarios"]["base"]
    assert wb["FTTP"]["E4"].value == pytest.approx(py["npv_per_premise"], abs=0.01)
    assert wb["FTTP"]["E5"].value == pytest.approx(py["irr"], abs=1e-6)


def test_live_tieouts_all_true(recalculated):
    _, wb = recalculated
    ws = wb["Controls"]
    for r in range(5, 10):
        assert ws.cell(row=r, column=6).value is True
