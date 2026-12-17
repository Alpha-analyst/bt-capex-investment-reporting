"""Build every output: clean data, model.json, Excel model, results pack, web data.

    python build.py            # all outputs
    python build.py --no-deck  # skip the PDF
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from btpack import data, deck, excel  # noqa: E402
from btpack.model import build_model  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-deck", action="store_true")
    args = ap.parse_args(argv)
    ds = data.load(ROOT)
    clean = data.write_clean(ds, ROOT)
    model = build_model(ds)
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    (out / "model.json").write_text(json.dumps(model, indent=1, default=float, allow_nan=False))
    (ROOT / "web" / "data").mkdir(parents=True, exist_ok=True)
    shutil.copy(out / "model.json", ROOT / "web" / "data" / "model.json")
    xlsx = ROOT / "model" / "BT_PI_Model.xlsx"
    res = excel.build(ds, xlsx)
    excel.add_register(res, model["controls"], xlsx)
    if not args.no_deck:
        deck.build(model, out / "Results_Pack.pdf", out / "slides")
    cs = model["controls_summary"]
    print(f"clean data  -> {clean.relative_to(ROOT)}")
    print(f"model       -> outputs/model.json, web/data/model.json")
    print(f"excel       -> {xlsx.relative_to(ROOT)}")
    if not args.no_deck:
        print("deck        -> outputs/Results_Pack.pdf, outputs/slides/*.png")
    print(f"controls    -> {cs['pass']} pass, {cs['warn']} flag, {cs['fail']} fail")
    return 1 if cs["fail"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
