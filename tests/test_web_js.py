"""The web app's FTTP calculator (web/fttp.js) must match the Python engine."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from btpack import data
from btpack.model import build_model

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def test_js_matches_python():
    model = build_model(data.load())
    script = """
    const F = require(process.argv[1]); const s = JSON.parse(require('fs').readFileSync(0, 'utf8'));
    const out = {}; for (const [k, v] of Object.entries(s)) { const r = F.evaluate(v.inputs); out[k] = {npv: r.npv, irr: r.irr}; }
    console.log(JSON.stringify(out));"""
    res = subprocess.run(["node", "-e", script, str(ROOT / "web" / "fttp.js")],
                         input=json.dumps(model["fttp"]["scenarios"]), capture_output=True, text=True, check=True)
    js = json.loads(res.stdout)
    for name, py in model["fttp"]["scenarios"].items():
        assert js[name]["npv"] == pytest.approx(py["npv_per_premise"], abs=1e-6)
        assert js[name]["irr"] == pytest.approx(py["irr"], abs=1e-9)
