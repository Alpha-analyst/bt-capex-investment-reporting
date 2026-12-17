# BT Group · Capex & Investment Reporting Pack

> This project is **Episode 9: The £1.9bn phantom** of [Alpha Analyst](https://alpha-analyst.github.io/#ep-bt-capex-investment-reporting), my portfolio told as a manga.

A half-year results pack for BT Group, built the way a Performance & Investment (P&I) reporting team would build it: every figure traced to a page of BT's own releases, a controls tab that reconciles units to group, a budget-vs-actual with commentary, a full-fibre (FTTP) investment case, and a three-year driver forecast checked against BT's guidance.

**Live app:** [alpha-analyst.github.io/bt-capex-investment-reporting](https://alpha-analyst.github.io/bt-capex-investment-reporting/) · **Excel model:** [`model/BT_PI_Model.xlsx`](model/BT_PI_Model.xlsx) · **Results pack:** [`outputs/Results_Pack.pdf`](outputs/Results_Pack.pdf)

![Overview](docs/screenshots/overview.png)

## Three results

1. **The £1.9bn "guidance cut" is a change of basis.** BT's FY27 revenue guidance moved from £19.0–19.5bn (May 2026) to £17.1–17.6bn (Nov 2026). International became a discontinued operation after the June 2026 Verizon JV agreement. Its H1 FY27 run-rate (£923m × 2) explains £1,846m of the £1,900m; the mapping table leaves £54m unexplained.
2. **Profit is on plan, cash is not yet.** Against phased guidance, H1 FY27 revenue is £144m ahead and EBITDA £4m ahead, but normalised FCF is £464m behind. BT needs £1,764m of normalised FCF in H2 to reach c.£2.0bn, and capex has to fall to £1,968m in H2 (H1: £2,282m).
3. **On a standalone basis, full fibre is close to break-even.** At base assumptions (£450 build cost, 60% terminal take-up, 8% discount rate) a premise passed returns an IRR of 6.0% and an NPV of −£111. The investment case leans on defensive value: keeping the lines that would otherwise move to rival networks (825k broadband line losses in FY26).

## Controls first

A reporting pack is only as good as its tie-outs, so the controls tab comes first. 17 checks, 16 pass and 1 is flagged for commentary:

| Check | What it catches |
|---|---|
| Units + Other + eliminations = group (revenue, EBITDA, nFCF, four periods) | A naive "totals = sum of units" test fails at BT, because Openreach sells to Consumer and Business. Eliminations are £3.4bn a year. |
| Capex: the undisclosed "Other" line is shown and under 2% of group | A unit capex figure taken from the wrong table |
| H1 normalised FCF rebuilt from the cash flow statement | Pension deficit payments (£780m in H1) counted inside nFCF. BT defines nFCF before them (FY26 release glossary, p.11). |
| H1 figures on the continuing basis only | Comparing an old-basis H1 FY26 (with International) to continuing H1 FY27 |
| FTTP take-up = connections ÷ premises passed | A KPI taken from the wrong date |
| May-to-Nov guidance change explained by International | Reporting a re-basing as a profit warning |
| Forecast inside BT's guidance and mid-term outlook | A forecast that drifts from what management told the market |

The flag: the build-driven forecast puts FY27 capex at £4,389m, £89m above the top of BT's £4.2–4.3bn range. Either H2 build slows or non-network spend falls. That's a question for the business, not a data error.

The Excel workbook has the same checks as live formulas (`Controls` tab), and `tests/test_excel.py` recalculates the workbook in LibreOffice and checks that every formula agrees with the Python engine.

## What's inside

| Part | File | What it does |
|---|---|---|
| Data layer | `data/raw/extracted_facts.csv` | 143 reported figures: period, basis, unit, metric, value, source document, page |
| | `data/raw/guidance.csv`, `market_context.csv`, `source_log.csv` | Guidance (May and Nov 2026), Ofcom and Virgin Media O2 context, document list |
| Assumptions | `config/assumptions.yaml` | Every assumption, separate from the facts, with a note on where it comes from |
| Engine | `src/btpack/` | `analysis.py` (variances, bridges, budget, re-presentation), `fttp.py` (per-premise return), `forecast.py`, `controls.py` |
| Excel model | `model/BT_PI_Model.xlsx` | 11 tabs. Inputs are values; every calculation is a formula. Change the scenario on `Assumptions!C4`. |
| Results pack | `outputs/Results_Pack.pdf`, `outputs/slides/` | Six slides: headline, unit bridges, cash and budget, re-presentation, FTTP, forecast and controls |
| Web app | `web/` | Eight tabs, interactive FTTP calculator, scenario toggle, searchable fact table. Static, so it runs on GitHub Pages. |
| Tests | `tests/` | 18 tests: tie-outs, cash rebuild, FTTP maths, Excel = Python, JavaScript = Python |

## How to run

```bash
pip install -r requirements.txt
python build.py          # data/clean, outputs/, model/BT_PI_Model.xlsx, web/data/model.json
pytest -q                # needs LibreOffice for the Excel test (skipped if absent)
python -m http.server -d web 8000   # then open http://localhost:8000
```

## Method

**Basis.** FY25 and FY26 are on the old basis (with International), from the FY26 release (21 May 2026). H1 FY26 and H1 FY27 are on the continuing, re-presented basis, from the H1 FY27 release (5 Nov 2026). The two are never mixed in one comparison.

**Budget.** BT publishes no internal budget. The budget is the midpoint of the November FY27 guidance, phased to H1 using the share of last year that H1 represented. FY26 continuing is approximated as FY26 minus International, so the phasing is approximate and labelled as such.

**Cash.** H1 normalised FCF = cash from operations − cash capex − interest − leases − tax, with pension deficit payments and specific items added back, as BT's definition requires. It rebuilds H1 FY27 to the pound and H1 FY26 within £22m.

**Full fibre.** One premise is built in year 0. Take-up follows `terminal × (1 − e^(−k·t))`, with `k` set so a three-year-old cohort sits at today's 41% network take-up. Each connected line earns the incremental share of the wholesale rental at Openreach's FY26 EBITDA margin (68.3%), plus an opex saving, and connections cost money as take-up rises.

**Forecast.** FY27E = H1 actual + H2 at the H1 run-rate, with Openreach capex driven by premises built × build cost + connections × connection cost + the H1 non-build residual. FY28E–FY29E roll forward on unit growth rates and the build plan.

## Assumptions and limitations

- Build cost per premise isn't disclosed. BT said £250–300 in Nov 2021 ([The Register](https://www.theregister.com/2021/11/04/bt_openreach_markets/)). The base uses £450 for inflation and a more rural mix, and the sensitivity grid runs £300–600.
- Wholesale ARPU, connection cost, incremental share and opex saving are assumptions, to be checked against Openreach's price list.
- Openreach capex ÷ premises built (£661 in FY26) is an upper bound: it includes connections, maintenance and IT.
- BT reports half-yearly. This is a half-year pack, not a monthly one.
- TalkTalk (bought 5 Oct 2026) is excluded, as it is from BT's guidance: it isn't consolidated while a CMA order applies.
- Virgin Media O2 and Ofcom figures were read on 14 Dec 2026. BT figures were read from BT's releases on 17 Dec 2026.

## Sources

| Document | Published |
|---|---|
| [BT Group: Results for the full year to 31 March 2026](https://www.bt.com/content/dam/bt-plc/assets/documents/investors/financial-reporting-and-news/quarterly-results/fy26/h2/fy26-release.pdf) | 21 May 2026 |
| [BT Group: Results for the half year to 30 September 2026](https://www.bt.com/content/dam/bt-plc/assets/documents/investors/financial-reporting-and-news/quarterly-results/fy27/h1/h1-fy27-media-release.pdf) | 5 Nov 2026 |
| [Ofcom: Connected Nations UK 2026](https://www.ofcom.org.uk/phones-and-broadband/coverage-and-speeds/nine-in-10-homes-can-now-get-gigabit-broadband) | 1 Dec 2026 |
| [Virgin Media O2: Q3 2026 earnings release](https://news.virginmediao2.co.uk/wp-content/uploads/2026/11/Virgin-Media-O2-Q3-2026-Earnings-Release.pdf) | 3 Nov 2026 |

## Screenshots

| Full fibre | Re-presentation |
|---|---|
| ![FTTP](docs/screenshots/fttp.png) | ![Re-presentation](docs/screenshots/rebase.png) |
| **Cash & budget** | **Forecast** |
| ![Cash](docs/screenshots/cash.png) | ![Forecast](docs/screenshots/forecast.png) |

## Interview notes

- **Why capex per premise matters:** it sets the return on the whole build. At £450 and 60% take-up the standalone NPV is slightly negative; every £75 off the build cost adds about £75 of NPV per premise.
- **How I'd run the pack inside BT:** the same fact table, fed from the ledger instead of a PDF, with the controls tab run before any commentary is written.
- **One control and what it catches:** the eliminations line. Without it, units sum to £3.4bn more than group revenue.

---
Built by Subhadip Pal from BT Group's published results. Not affiliated with or endorsed by BT. MIT licence.
