"""Build model/BT_PI_Model.xlsx with live formulas.

Inputs (Data, Guidance, Assumptions) are values. Every calculation tab is a
formula that points back to them, so changing an assumption or a fact flows
through the workbook. The Python engine computes the same numbers, and
tests/test_excel.py checks the two agree after a LibreOffice recalculation.
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .data import Dataset

NAVY = "0B1F3A"
INK = "1A1A1A"
MUTED = "6B7280"
INPUT_FILL = PatternFill("solid", fgColor="FFF7E0")
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
SUB_FILL = PatternFill("solid", fgColor="E8EDF5")
GREEN = PatternFill("solid", fgColor="D9F2E3")
RED = PatternFill("solid", fgColor="FBDADA")
AMBER = PatternFill("solid", fgColor="FFF1CC")
THIN = Side(style="thin", color="D0D5DD")
NUM = '#,##0;(#,##0);"–"'
NUM1 = '#,##0.0;(#,##0.0);"–"'
PCT = '0.0%;(0.0%);"–"'

PERIODS = [("FY25", "old"), ("FY26", "old"), ("H1FY26", "continuing"), ("H1FY27", "continuing")]
LINES = ["Consumer", "Business", "International", "Openreach", "Other", "Eliminations"]
METRICS = [("adj_revenue", "Adjusted revenue"), ("adj_ebitda", "Adjusted EBITDA"),
           ("capex", "Capex (excl. spectrum)"), ("normalised_fcf", "Normalised free cash flow")]


def _head(ws, row, values, widths=None):
    for i, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=i, value=v)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
        c.alignment = Alignment(horizontal="center" if i > 1 else "left", vertical="center", wrap_text=True)
    if widths:
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w


def _title(ws, text, sub):
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=14, color=NAVY)
    ws["A2"] = sub
    ws["A2"].font = Font(italic=True, color=MUTED)


def sumifs(period, basis, unit, metric):
    return (f'SUMIFS(Data!$E:$E,Data!$A:$A,"{period}",Data!$B:$B,"{basis}",'
            f'Data!$C:$C,"{unit}",Data!$D:$D,"{metric}")')


def build(ds: Dataset, path: Path) -> dict:
    wb = Workbook()
    refs: dict = {}

    # ---------------- README
    ws = wb.active
    ws.title = "README"
    _title(ws, "BT Group: capex & investment reporting model", "Continuing-operations basis from H1 FY27. All figures £m unless stated.")
    notes = [
        "How it works: Data (reported facts) and Assumptions (yellow cells) are the only inputs.",
        "Units, Variance, Budget_vs_Actual, FTTP, Forecast and Controls are formulas only.",
        "Change the scenario on Assumptions!C4 (base / bull / bear) and FTTP and Forecast update.",
        "Budget = midpoint of BT's 5 Nov 2026 FY27 guidance. BT publishes no internal budget.",
        "International is a discontinued operation from H1 FY27 (Verizon JV, June 2026).",
        "TalkTalk (bought 5 Oct 2026) is not consolidated and is excluded, as in BT's guidance.",
        "Source of every figure: Data!G:H (document id and page). Document list: Sources.",
        "Built by src/btpack/excel.py; numbers cross-checked against the Python engine in tests.",
    ]
    for i, n in enumerate(notes, start=4):
        ws.cell(row=i, column=1, value=n)
    ws.column_dimensions["A"].width = 110

    # ---------------- Sources
    ws = wb.create_sheet("Sources")
    _head(ws, 1, list(ds.sources.columns), [10, 60, 18, 12, 90, 12, 18])
    for r, row in enumerate(ds.sources.itertuples(index=False), start=2):
        for c, v in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=v)

    # ---------------- Data
    ws = wb.create_sheet("Data")
    cols = ["period", "basis", "unit", "metric", "value", "uom", "source_id", "page", "note"]
    _head(ws, 1, cols, [10, 13, 14, 26, 12, 10, 10, 8, 60])
    for r, row in enumerate(ds.facts[cols].itertuples(index=False), start=2):
        for c, v in enumerate(row, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            if c == 5:
                cell.number_format = NUM1
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:I{len(ds.facts) + 1}"

    # ---------------- Guidance
    ws = wb.create_sheet("Guidance")
    gcols = ["issued", "basis", "metric", "low", "high", "uom", "source_id", "page", "note"]
    _head(ws, 1, gcols + ["mid"], [12, 12, 22, 10, 10, 8, 10, 6, 40, 10])
    for r, row in enumerate(ds.guidance[gcols].itertuples(index=False), start=2):
        for c, v in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=v)
        ws.cell(row=r, column=10, value=f"=(D{r}+E{r})/2").number_format = NUM

    def gmid(issued, metric):
        return (f'SUMIFS(Guidance!$J:$J,Guidance!$A:$A,"{issued}",Guidance!$C:$C,"{metric}")')

    def glo(issued, metric, col="D"):
        return f'SUMIFS(Guidance!${col}:${col},Guidance!$A:$A,"{issued}",Guidance!$C:$C,"{metric}")'

    # ---------------- Assumptions
    ws = wb.create_sheet("Assumptions")
    _title(ws, "Assumptions", "Yellow cells are inputs. Nothing on this tab is a reported BT figure.")
    ws["B4"] = "Scenario"
    ws["C4"] = "base"
    ws["C4"].fill = INPUT_FILL
    ws["C4"].font = Font(bold=True)
    dv = DataValidation(type="list", formula1='"base,bull,bear"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add("C4")
    refs["scenario"] = "Assumptions!$C$4"

    a = ds.assumptions
    _row = 6
    ws.cell(row=_row, column=2, value="FTTP drivers").font = Font(bold=True, color=NAVY)
    _row += 1
    for c, h in enumerate(["driver", "base", "bull", "bear", "selected"], start=2):
        ws.cell(row=_row, column=c, value=h).font = Font(bold=True)
    fttp_rows = {}
    for d in ["build_cost", "connect_cost", "wholesale_arpu", "incremental_share", "opex_saving", "terminal_takeup", "discount_rate"]:
        _row += 1
        ws.cell(row=_row, column=2, value=d)
        for c, s in zip((3, 4, 5), ("base", "bull", "bear")):
            cell = ws.cell(row=_row, column=c, value=a["fttp"]["scenarios"][s][d])
            cell.fill = INPUT_FILL
        ws.cell(row=_row, column=6, value=f'=INDEX(C{_row}:E{_row},MATCH($C$4,$C$7:$E$7,0))')
        fttp_rows[d] = f"Assumptions!$F${_row}"
    _row += 1
    ws.cell(row=_row, column=2, value="ebitda_margin (Openreach FY26, derived)")
    ws.cell(row=_row, column=6, value=f'={sumifs("FY26", "old", "Openreach", "adj_ebitda")}/{sumifs("FY26", "old", "Openreach", "adj_revenue")}')
    fttp_rows["ebitda_margin"] = f"Assumptions!$F${_row}"
    _row += 1
    ws.cell(row=_row, column=2, value="network_takeup (H1 FY27, reported)")
    ws.cell(row=_row, column=6, value=f'={sumifs("H1FY27", "continuing", "Openreach", "fttp_takeup_reported")}/100')
    fttp_rows["network_takeup"] = f"Assumptions!$F${_row}"
    _row += 1
    ws.cell(row=_row, column=2, value="calibration_age (years)")
    ws.cell(row=_row, column=6, value=3).fill = INPUT_FILL
    fttp_rows["calibration_age"] = f"Assumptions!$F${_row}"
    refs["fttp"] = fttp_rows

    _row += 2
    ws.cell(row=_row, column=2, value="Forecast drivers").font = Font(bold=True, color=NAVY)
    _row += 1
    hdr = _row
    for c, h in enumerate(["driver", "base", "bull", "bear", "selected"], start=2):
        ws.cell(row=_row, column=c, value=h).font = Font(bold=True)
    fc_rows = {}
    fs = a["forecast"]["scenarios"]
    drivers = ["consumer_growth", "business_growth", "openreach_growth", "openreach_margin_step", "build_cost_inflation"]
    for d in drivers + ["wc_other_FY27", "wc_other_FY28", "wc_other_FY29"]:
        _row += 1
        ws.cell(row=_row, column=2, value=d)
        for c, s in zip((3, 4, 5), ("base", "bull", "bear")):
            v = fs[s]["wc_other"][int(d[-1]) - 7] if d.startswith("wc_other") else fs[s][d]
            ws.cell(row=_row, column=c, value=v).fill = INPUT_FILL
        ws.cell(row=_row, column=6, value=f'=INDEX(C{_row}:E{_row},MATCH($C$4,$C${hdr}:$E${hdr},0))')
        fc_rows[d] = f"Assumptions!$F${_row}"
    _row += 2
    ws.cell(row=_row, column=2, value="Build plan (all scenarios)").font = Font(bold=True, color=NAVY)
    f = a["forecast"]
    for k, v in [("premises_passed_end_FY27", f["premises_passed_end"]["FY27"]),
                 ("premises_passed_end_FY28", f["premises_passed_end"]["FY28"]),
                 ("premises_passed_end_FY29", f["premises_passed_end"]["FY29"]),
                 ("h2_connection_net_adds_FY27", f["h2_connection_net_adds_fy27"]),
                 ("connection_net_adds_FY28", f["connection_net_adds"]["FY28"]),
                 ("connection_net_adds_FY29", f["connection_net_adds"]["FY29"]),
                 ("non_openreach_capex_change", f["non_openreach_capex_change"])]:
        _row += 1
        ws.cell(row=_row, column=2, value=k)
        ws.cell(row=_row, column=6, value=v).fill = INPUT_FILL
        fc_rows[k] = f"Assumptions!$F${_row}"
    refs["forecast"] = fc_rows
    for col, w in zip("ABCDEF", (2, 42, 10, 10, 10, 12)):
        ws.column_dimensions[col].width = w

    # ---------------- Units
    ws = wb.create_sheet("Units")
    _title(ws, "Results by unit", "FY on the old basis (with International); H1 on the continuing, re-presented basis.")
    r = 4
    unit_refs = {}
    for metric, label in METRICS:
        _head(ws, r, [label + " (£m)"] + [p for p, _ in PERIODS], [40, 12, 12, 12, 12])
        top = r + 1
        for i, line in enumerate(LINES):
            ws.cell(row=top + i, column=1, value=line)
            for j, (p, b) in enumerate(PERIODS, start=2):
                cell = ws.cell(row=top + i, column=j, value=f"={sumifs(p, b, line, metric)}")
                cell.number_format = NUM
                unit_refs[(metric, line, p)] = f"Units!${get_column_letter(j)}${top + i}"
        last = top + len(LINES) - 1
        der = last + 1
        ws.cell(row=der, column=1, value="Other / not disclosed (derived)").font = Font(italic=True, color=MUTED)
        grp, tot, chk = der + 1, der + 2, der + 3
        ws.cell(row=grp, column=1, value="Group (reported)").font = Font(bold=True)
        ws.cell(row=tot, column=1, value="Sum of lines")
        ws.cell(row=chk, column=1, value="Check: group − sum (should be 0)")
        for j, (p, b) in enumerate(PERIODS, start=2):
            col = get_column_letter(j)
            g = ws.cell(row=grp, column=j, value=f"={sumifs(p, b, 'Group', metric)}")
            g.number_format, g.font = NUM, Font(bold=True)
            if metric == "capex":
                ws.cell(row=der, column=j, value=f"={col}{grp}-SUM({col}{top}:{col}{last})").number_format = NUM
            else:
                ws.cell(row=der, column=j, value=0).number_format = NUM
            ws.cell(row=tot, column=j, value=f"=SUM({col}{top}:{col}{der})").number_format = NUM
            c = ws.cell(row=chk, column=j, value=f"={col}{grp}-{col}{tot}")
            c.number_format = NUM
            unit_refs[(metric, "Group", p)] = f"Units!${col}${grp}"
            unit_refs[(metric, "Derived", p)] = f"Units!${col}${der}"
            unit_refs[(metric, "Check", p)] = f"Units!${col}${chk}"
        r = chk + 3
    refs["units"] = unit_refs

    # ---------------- Variance (H1 FY27 vs H1 FY26)
    ws = wb.create_sheet("Variance")
    _title(ws, "H1 FY27 vs H1 FY26 (continuing, re-presented)", "Favourable = higher revenue, EBITDA and nFCF; lower capex.")
    _head(ws, 4, ["Metric", "Line", "H1 FY26", "H1 FY27", "Change", "Change %", "Fav/Adv"], [28, 30, 12, 12, 12, 11, 10])
    r = 5
    for metric, label in METRICS:
        for line in ["Consumer", "Business", "Openreach", "Other", "Eliminations", "Derived", "Group"]:
            if line == "Derived" and metric != "capex":
                continue
            if line == "Eliminations" and metric != "adj_revenue":
                continue
            if line == "Other" and metric == "capex":
                continue
            ws.cell(row=r, column=1, value=label)
            ws.cell(row=r, column=2, value="Other / not disclosed (derived)" if line == "Derived" else line)
            ws.cell(row=r, column=3, value=f"={unit_refs[(metric, line, 'H1FY26')]}").number_format = NUM
            ws.cell(row=r, column=4, value=f"={unit_refs[(metric, line, 'H1FY27')]}").number_format = NUM
            ws.cell(row=r, column=5, value=f"=D{r}-C{r}").number_format = NUM
            ws.cell(row=r, column=6, value=f'=IF(C{r}=0,"",(D{r}-C{r})/ABS(C{r}))').number_format = PCT
            fav = f'=IF(E{r}=0,"–",IF(E{r}<0,"Fav","Adv"))' if metric == "capex" else f'=IF(E{r}=0,"–",IF(E{r}>0,"Fav","Adv"))'
            ws.cell(row=r, column=7, value=fav)
            if line == "Group":
                for c in range(1, 8):
                    ws.cell(row=r, column=c).font = Font(bold=True)
                    ws.cell(row=r, column=c).fill = SUB_FILL
            r += 1
        r += 1
    ws.conditional_formatting.add(f"G5:G{r}", CellIsRule(operator="equal", formula=['"Fav"'], fill=GREEN))
    ws.conditional_formatting.add(f"G5:G{r}", CellIsRule(operator="equal", formula=['"Adv"'], fill=RED))

    # ---------------- Budget vs actual
    ws = wb.create_sheet("Budget_vs_Actual")
    _title(ws, "H1 FY27 actual vs phased FY27 'budget'",
           "Budget = Nov 2026 guidance midpoint × H1 share of last year (FY26 continuing ≈ FY26 old basis − International).")
    _head(ws, 4, ["Metric", "FY27 guidance low", "high", "Budget (mid)", "H1 FY26", "FY26 continuing (approx.)",
                  "H1 share", "H1 budget", "H1 actual", "Variance", "Var %", "H2 needed for mid"],
          [26, 12, 10, 12, 11, 14, 10, 12, 11, 11, 9, 14])
    bva = {}
    for i, (metric, label) in enumerate(METRICS):
        r = 5 + i
        ws.cell(row=r, column=1, value=label)
        ws.cell(row=r, column=2, value=f"={glo('2026-11-05', metric, 'D')}").number_format = NUM
        ws.cell(row=r, column=3, value=f"={glo('2026-11-05', metric, 'E')}").number_format = NUM
        ws.cell(row=r, column=4, value=f"=(B{r}+C{r})/2").number_format = NUM
        ws.cell(row=r, column=5, value=f"={unit_refs[(metric, 'Group', 'H1FY26')]}").number_format = NUM
        ws.cell(row=r, column=6, value=f"={unit_refs[(metric, 'Group', 'FY26')]}-{unit_refs[(metric, 'International', 'FY26')]}").number_format = NUM
        ws.cell(row=r, column=7, value=f"=E{r}/F{r}").number_format = PCT
        ws.cell(row=r, column=8, value=f"=D{r}*G{r}").number_format = NUM
        ws.cell(row=r, column=9, value=f"={unit_refs[(metric, 'Group', 'H1FY27')]}").number_format = NUM
        ws.cell(row=r, column=10, value=f"=I{r}-H{r}").number_format = NUM
        ws.cell(row=r, column=11, value=f"=J{r}/H{r}").number_format = PCT
        ws.cell(row=r, column=12, value=f"=D{r}-I{r}").number_format = NUM
        bva[metric] = {"h1_budget": f"Budget_vs_Actual!$H${r}", "h2": f"Budget_vs_Actual!$L${r}"}
    refs["bva"] = bva

    # ---------------- FTTP
    ws = wb.create_sheet("FTTP")
    F = refs["fttp"]
    _title(ws, "FTTP return per premise passed", "Scenario follows Assumptions!C4. Take-up curve: terminal × (1 − e^(−k·t)).")
    labels = [("Build cost (£)", F["build_cost"]), ("Connection cost (£)", F["connect_cost"]),
              ("Wholesale ARPU (£/month)", F["wholesale_arpu"]), ("Incremental share", F["incremental_share"]),
              ("Opex saving (£/line/yr)", F["opex_saving"]), ("Terminal take-up", F["terminal_takeup"]),
              ("Discount rate", F["discount_rate"]), ("EBITDA margin", F["ebitda_margin"]),
              ("Network take-up today", F["network_takeup"]), ("Calibration age (yrs)", F["calibration_age"])]
    for i, (lab, ref) in enumerate(labels, start=4):
        ws.cell(row=i, column=1, value=lab)
        ws.cell(row=i, column=2, value=f"={ref}")
    ws["A14"] = "k (curve speed)"
    ws["B14"] = "=-LN(1-MIN(B12/B9,0.999))/B13"
    ws["A15"] = "Margin per connected line (£/yr)"
    ws["B15"] = "=B6*12*B7*B11+B8"
    _head(ws, 18, ["Year", "Take-up", "Margin", "Connection capex", "Build capex", "Cash flow", "Cumulative"],
          [34, 12, 12, 16, 12, 12, 12])
    for t in range(0, 26):
        r = 19 + t
        ws.cell(row=r, column=1, value=t)
        ws.cell(row=r, column=2, value=f"=IF(A{r}=0,0,$B$9*(1-EXP(-$B$14*A{r})))").number_format = PCT
        ws.cell(row=r, column=3, value=f"=B{r}*$B$15").number_format = NUM1
        ws.cell(row=r, column=4, value="=0" if t == 0 else f"=-(B{r}-B{r - 1})*$B$5").number_format = NUM1
        ws.cell(row=r, column=5, value="=-$B$4" if t == 0 else "=0").number_format = NUM1
        ws.cell(row=r, column=6, value=f"=C{r}+D{r}+E{r}").number_format = NUM1
        ws.cell(row=r, column=7, value=f"=F{r}" if t == 0 else f"=G{r - 1}+F{r}").number_format = NUM1
    ws["D4"] = "NPV per premise (£)"
    ws["E4"] = "=F19+NPV(B10,F20:F44)"
    ws["D5"] = "IRR"
    ws["E5"] = "=IRR(F19:F44)"
    ws["D6"] = "Payback year (first year cumulative ≥ 0)"
    ws["E6"] = '=IFERROR(INDEX(A19:A44,MATCH(TRUE,INDEX(G19:G44>=0,0),0)),"none")'
    ws["D7"] = "Depreciation per premise, 20/25/30-yr life (£/yr)"
    ws["E7"] = "=B4/20"
    ws["F7"] = "=B4/25"
    ws["G7"] = "=B4/30"
    for c in ("E4", "E7", "F7", "G7"):
        ws[c].number_format = NUM1
    ws["E5"].number_format = PCT
    for c in ("E4", "E5", "E6"):
        ws[c].font = Font(bold=True, color=NAVY)
    refs["fttp_npv"] = "FTTP!$E$4"
    refs["fttp_irr"] = "FTTP!$E$5"

    # ---------------- Forecast
    ws = wb.create_sheet("Forecast")
    C = refs["forecast"]
    _title(ws, "Driver forecast FY27E–FY29E (continuing, excl. TalkTalk)",
           "FY27E = H1 actual + H2 at H1 run-rate; Openreach capex is build-driven. Scenario follows Assumptions!C4.")
    _head(ws, 4, ["£m", "H1 FY27 actual", "FY27E", "FY28E", "FY29E"], [44, 14, 12, 12, 12])
    U = unit_refs
    rows = {}
    rr = [5]

    def line(name, b, c, d, e, fmt=NUM, bold=False):
        r = rr[0]
        ws.cell(row=r, column=1, value=name)
        for col, v in zip((2, 3, 4, 5), (b, c, d, e)):
            if v is None:
                continue
            cell = ws.cell(row=r, column=col, value=v)
            cell.number_format = fmt
            if bold:
                cell.font = Font(bold=True)
        if bold:
            ws.cell(row=r, column=1).font = Font(bold=True)
        rows[name] = r
        rr[0] += 1
        return r

    growth = {"Consumer": C["consumer_growth"], "Business": C["business_growth"], "Openreach": C["openreach_growth"]}
    for u in ("Consumer", "Business", "Openreach", "Other"):
        g = growth.get(u)
        r = rr[0]
        line(f"Revenue: {u}", f"={U[('adj_revenue', u, 'H1FY27')]}", f"=B{r}*2",
             f"=C{r}*(1+{g})" if g else f"=C{r}", f"=D{r}*(1+{g})" if g else f"=D{r}")
    r_or = rows["Revenue: Openreach"]
    r = rr[0]
    line("Revenue: Eliminations (ratio to Openreach)", f"={U[('adj_revenue', 'Eliminations', 'H1FY27')]}",
         f"=$B{r}/$B{r_or}*C{r_or}", f"=$B{r}/$B{r_or}*D{r_or}", f"=$B{r}/$B{r_or}*E{r_or}")
    r_rev = line("Adjusted revenue", f"=SUM(B5:B{r})", f"=SUM(C5:C{r})", f"=SUM(D5:D{r})", f"=SUM(E5:E{r})", bold=True)
    rr[0] += 1
    m_rows = {}
    for u in ("Consumer", "Business", "Openreach"):
        r = rr[0]
        rv = rows[f"Revenue: {u}"]
        step = C["openreach_margin_step"] if u == "Openreach" else "0"
        m_rows[u] = line(f"EBITDA margin: {u}", f"={U[('adj_ebitda', u, 'H1FY27')]}/B{rv}", f"=B{r}",
                         f"=C{r}+{step}", f"=D{r}+{step}", fmt=PCT)
    e_start = rr[0]
    for u in ("Consumer", "Business", "Openreach"):
        rv, rm = rows[f"Revenue: {u}"], m_rows[u]
        line(f"EBITDA: {u}", f"={U[('adj_ebitda', u, 'H1FY27')]}", f"=C{rv}*C{rm}", f"=D{rv}*D{rm}", f"=E{rv}*E{rm}")
    r = rr[0]
    line("EBITDA: Other", f"={U[('adj_ebitda', 'Other', 'H1FY27')]}", f"=B{r}*2", f"=C{r}", f"=D{r}")
    r_e = line("Adjusted EBITDA", f"=SUM(B{e_start}:B{r})", f"=SUM(C{e_start}:C{r})", f"=SUM(D{e_start}:D{r})",
               f"=SUM(E{e_start}:E{r})", bold=True)
    rr[0] += 1
    H1 = "H1FY27"
    r_pass = line("FTTP premises passed, end (m)", f"={sumifs(H1, 'continuing', 'Openreach', 'fttp_premises_passed')}",
                  f"={C['premises_passed_end_FY27']}", f"={C['premises_passed_end_FY28']}", f"={C['premises_passed_end_FY29']}", fmt="0.0")
    r_built = line("Premises built in year (m)", f"={sumifs(H1, 'continuing', 'Openreach', 'fttp_built_in_period')}",
                   f"=B{rr[0]}+C{r_pass}-B{r_pass}", f"=D{r_pass}-C{r_pass}", f"=E{r_pass}-D{r_pass}", fmt="0.00")
    r_adds = line("FTTP connection net adds (m)", f"={sumifs(H1, 'continuing', 'Openreach', 'fttp_net_adds')}",
                  f"=B{rr[0]}+{C['h2_connection_net_adds_FY27']}", f"={C['connection_net_adds_FY28']}", f"={C['connection_net_adds_FY29']}", fmt="0.00")
    r_bc = line("Build cost per premise (£)", f"={F['build_cost']}", f"=B{rr[0]}",
                f"=$B{rr[0]}*(1+{C['build_cost_inflation']})^1", f"=$B{rr[0]}*(1+{C['build_cost_inflation']})^2", fmt=NUM)
    r_cc = line("Connection cost (£)", f"={F['connect_cost']}", f"=B{rr[0]}", f"=B{rr[0]}", f"=B{rr[0]}", fmt=NUM)
    r_orc = rr[0]
    line("Openreach capex", f"={U[('capex', 'Openreach', 'H1FY27')]}",
         f"=B{r_orc}+(C{r_pass}-B{r_pass})*C{r_bc}+{C['h2_connection_net_adds_FY27']}*C{r_cc}+B{r_orc + 1}",
         f"=D{r_built}*D{r_bc}+D{r_adds}*D{r_cc}+B{r_orc + 1}*2",
         f"=E{r_built}*E{r_bc}+E{r_adds}*E{r_cc}+B{r_orc + 1}*2")
    line("  of which non-build residual (H1, derived)", f"=B{r_orc}-B{r_built}*B{r_bc}-B{r_adds}*B{r_cc}", None, None, None)
    r_non = rr[0]
    line("Non-Openreach capex", f"={U[('capex', 'Group', 'H1FY27')]}-{U[('capex', 'Openreach', 'H1FY27')]}",
         f"=B{r_non}*2", f"=C{r_non}*(1+{C['non_openreach_capex_change']})", f"=D{r_non}*(1+{C['non_openreach_capex_change']})")
    r_cap = line("Capex (excl. spectrum)", f"=B{r_orc}+B{r_non}", f"=C{r_orc}+C{r_non}", f"=D{r_orc}+D{r_non}",
                 f"=E{r_orc}+E{r_non}", bold=True)
    rr[0] += 1
    cash = {}
    for k, lab in (("interest_paid", "Interest paid"), ("lease_payments", "Lease payments"), ("tax_paid", "Tax paid")):
        r = rr[0]
        cash[k] = line(lab, f"={sumifs(H1, 'continuing', 'Group', k)}", f"=B{r}*2", f"=C{r}", f"=D{r}")
    r_wc = line("Working capital & other", None, f"={C['wc_other_FY27']}", f"={C['wc_other_FY28']}", f"={C['wc_other_FY29']}")
    r_fcf = line("Normalised FCF", None,
                 *[f"={c}{r_e}-{c}{r_cap}-{c}{cash['interest_paid']}-{c}{cash['lease_payments']}-{c}{cash['tax_paid']}+{c}{r_wc}" for c in "CDE"],
                 bold=True)
    line("Capex intensity", f"=B{r_cap}/B{r_rev}", f"=C{r_cap}/C{r_rev}", f"=D{r_cap}/D{r_rev}", f"=E{r_cap}/E{r_rev}", fmt=PCT)
    refs["forecast_rows"] = {"adj_revenue": r_rev, "adj_ebitda": r_e, "capex": r_cap, "normalised_fcf": r_fcf}

    # ---------------- Controls
    ws = wb.create_sheet("Controls")
    _title(ws, "Controls", "Live formula checks (TRUE = pass). The full 17-check register from the Python engine follows.")
    _head(ws, 4, ["Check", "FY25", "FY26", "H1FY26", "H1FY27", "All pass?"], [58, 10, 10, 10, 10, 12])
    r = 5
    for metric, label in METRICS:
        ws.cell(row=r, column=1, value=f"{label}: group − sum of lines = 0 (±£1m)")
        for j, (p, _) in enumerate(PERIODS, start=2):
            ws.cell(row=r, column=j, value=f"=ABS({unit_refs[(metric, 'Check', p)]})<=1")
        ws.cell(row=r, column=6, value=f"=AND(B{r}:E{r})")
        r += 1
    ws.cell(row=r, column=1, value="Capex derived 'Other' under 2% of group")
    for j, (p, _) in enumerate(PERIODS, start=2):
        ws.cell(row=r, column=j, value=f"=ABS({unit_refs[('capex', 'Derived', p)]})/{unit_refs[('capex', 'Group', p)]}<0.02")
    ws.cell(row=r, column=6, value=f"=AND(B{r}:E{r})")
    r += 1
    ws.cell(row=r, column=1, value="FY27E inside Nov 2026 guidance (revenue, EBITDA, capex, nFCF ±£100m)")
    fr = refs["forecast_rows"]
    tests = []
    for metric, col in zip(("adj_revenue", "adj_ebitda", "capex", "normalised_fcf"), "BCDE"):
        pad = 100 if metric == "normalised_fcf" else 0
        cell = f"Forecast!$C${fr[metric]}"
        ws[f"{col}{r}"] = f"=AND({cell}>={glo('2026-11-05', metric, 'D')}-{pad},{cell}<={glo('2026-11-05', metric, 'E')}+{pad})"
        tests.append(f"{col}{r}")
    ws.cell(row=r, column=6, value=f"=AND(B{r}:E{r})")
    ws.cell(row=r + 1, column=1, value="(columns B–E here = revenue, EBITDA, capex, nFCF)").font = Font(italic=True, color=MUTED)
    last_live = r
    ws.conditional_formatting.add(f"B5:F{last_live}", CellIsRule(operator="equal", formula=["TRUE"], fill=GREEN))
    ws.conditional_formatting.add(f"B5:F{last_live}", CellIsRule(operator="equal", formula=["FALSE"], fill=RED))
    r = last_live + 4
    _head(ws, r, ["Python control register", "Status", "Area", "Detail", "What it catches"], [58, 10, 16, 70, 60])
    refs["controls_register_row"] = r + 1
    wb._btpack_refs = refs  # noqa: SLF001
    path.parent.mkdir(parents=True, exist_ok=True)
    return {"wb": wb, "refs": refs}


def add_register(result: dict, checks: list[dict], path: Path) -> None:
    wb = result["wb"]
    ws = wb["Controls"]
    r = result["refs"]["controls_register_row"]
    fills = {"pass": GREEN, "warn": AMBER, "fail": RED}
    for c in checks:
        ws.cell(row=r, column=1, value=f"{c['id']} {c['check']}")
        s = ws.cell(row=r, column=2, value=c["status"].upper())
        s.fill = fills[c["status"]]
        ws.cell(row=r, column=3, value=c["area"])
        ws.cell(row=r, column=4, value=c["detail"]).alignment = Alignment(wrap_text=True)
        ws.cell(row=r, column=5, value=c["catches"]).alignment = Alignment(wrap_text=True)
        r += 1
    for sheet in wb.worksheets:
        sheet.sheet_view.showGridLines = sheet.title in ("Data",)
    wb.save(path)
