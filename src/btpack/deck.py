"""Six-slide results pack (PDF) plus one PNG per slide, drawn with matplotlib."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

INK = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"
UP = "#257de0"      # increase (blue pole of the diverging pair)
DOWN = "#ec4647"    # decrease (red pole)
TOTAL = "#3d4b5c"   # totals
S1, S2, S3 = "#257de0", "#f47230", "#00b894"
NAVY = "#0b1f3a"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
})


def gbp(v, unit=""):
    return f"{'−' if v < 0 else ''}£{abs(v):,.0f}{unit}"


def _slide(title: str, subtitle: str):
    fig = plt.figure(figsize=(13.33, 7.5), dpi=100)
    fig.patch.set_facecolor("white")
    fig.text(0.04, 0.93, title, fontsize=22, fontweight="bold", color=NAVY)
    fig.text(0.04, 0.885, subtitle, fontsize=12, color=MUTED)
    fig.text(0.04, 0.03, "Source: BT Group results releases (FY26, 21 May 2026; H1 FY27, 5 Nov 2026); model by Subhadip Pal. "
             "£m unless stated. Derived figures labelled.", fontsize=8, color=MUTED)
    return fig


def waterfall(ax, steps, title, fmt="{:,.0f}"):
    run = 0.0
    xs, labels = range(len(steps)), []
    for i, s in enumerate(steps):
        if s["type"] == "total":
            ax.bar(i, s["value"], color=TOTAL, width=0.6)
            run = s["value"]
            y, v = s["value"], s["value"]
        else:
            v = s["value"]
            bottom = run if v >= 0 else run + v
            ax.bar(i, abs(v), bottom=bottom, color=UP if v >= 0 else DOWN, width=0.6)
            run += v
            y = run if v >= 0 else run - v
        labels.append(s["label"])
        txt = fmt.format(v) if s["type"] == "total" else ("+" if v >= 0 else "") + fmt.format(v)
        ax.annotate(txt, (i, max(y, run) if s["type"] != "total" else y), xytext=(0, 4),
                    textcoords="offset points", ha="center", fontsize=8.5, color=INK)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8.5)
    ax.set_title(title, loc="left", fontsize=12, color=INK, fontweight="bold")
    ax.yaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    totals = [s["value"] for s in steps if s["type"] == "total"]
    lo = min(totals) * 0.9 if min(totals) > 0 else min(0, min(totals) * 1.2)
    ax.set_ylim(bottom=lo)


def kpi(fig, x, y, label, value, note):
    fig.text(x, y, value, fontsize=26, fontweight="bold", color=NAVY)
    fig.text(x, y - 0.045, label, fontsize=11, color=INK)
    fig.text(x, y - 0.08, note, fontsize=9, color=MUTED)


def bullets(fig, x, y, lines, size=11, gap=0.055):
    for i, line in enumerate(lines):
        fig.text(x, y - i * gap, "•  " + line, fontsize=size, color=INK, wrap=True)


def build(model: dict, out_pdf: Path, png_dir: Path) -> list[Path]:
    png_dir.mkdir(parents=True, exist_ok=True)
    figs = []
    k = model["kpis"]
    bva = {r["metric"]: r for r in model["budget_vs_actual"]}

    # 1 Headline
    fig = _slide("H1 FY27: growth is back, cash is H2-weighted",
                 "BT Group, continuing operations (International now discontinued), H1 FY27 vs H1 FY26 re-presented")
    kpi(fig, 0.05, 0.72, "Adjusted revenue", f"£{k['revenue']:,.0f}m", f"{k['revenue_chg']:+.1%} vs H1 FY26")
    kpi(fig, 0.29, 0.72, "Adjusted EBITDA", f"£{k['ebitda']:,.0f}m", f"{k['ebitda_chg']:+.1%} vs H1 FY26")
    kpi(fig, 0.53, 0.72, "Capex", f"£{k['capex']:,.0f}m", f"{k['capex_chg']:+.1%} vs H1 FY26")
    kpi(fig, 0.77, 0.72, "Normalised FCF", f"£{k['nfcf']:,.0f}m", f"{k['nfcf_chg']:+.1%} vs H1 FY26")
    bullets(fig, 0.05, 0.50, model["commentary"][:5])
    figs.append(fig)

    # 2 Variance bridges
    fig = _slide("Openreach carried EBITDA; Business is the drag",
                 "Unit bridges, H1 FY26 → H1 FY27 (£m). Blue = increase, red = decrease.")
    ax1 = fig.add_axes([0.06, 0.18, 0.4, 0.6])
    waterfall(ax1, model["bridges"]["h1_revenue"], "Adjusted revenue")
    ax2 = fig.add_axes([0.56, 0.18, 0.4, 0.6])
    waterfall(ax2, model["bridges"]["h1_ebitda"], "Adjusted EBITDA")
    figs.append(fig)

    # 3 Cash and budget
    fig = _slide("Normalised FCF fell on lower operating cash flow",
                 "H1 normalised FCF rebuilt from the cash flow statement; budget = phased FY27 guidance midpoint")
    ax = fig.add_axes([0.05, 0.2, 0.5, 0.58])
    waterfall(ax, model["bridges"]["h1_fcf"], "Normalised FCF bridge, H1 FY26 → H1 FY27 (£m)")
    fig.text(0.60, 0.76, "H1 actual vs phased budget", fontsize=13, fontweight="bold", color=INK)
    y = 0.70
    fig.text(0.60, y, "Metric", fontsize=10, color=MUTED)
    for x, h in zip((0.77, 0.84, 0.91), ("Budget", "Actual", "Var.")):
        fig.text(x, y, h, fontsize=10, color=MUTED, ha="right")
    for m in ("adj_revenue", "adj_ebitda", "capex", "normalised_fcf"):
        r = bva[m]
        y -= 0.06
        fig.text(0.60, y, r["metric_label"], fontsize=10.5, color=INK)
        fig.text(0.77, y, f"{r['h1_budget']:,.0f}", fontsize=10.5, ha="right")
        fig.text(0.84, y, f"{r['h1_actual']:,.0f}", fontsize=10.5, ha="right")
        fig.text(0.91, y, f"{r['variance']:+,.0f}", fontsize=10.5, ha="right", color=INK)
        fig.text(0.925, y, "Fav" if r["favourable"] else "Adv", fontsize=9.5, color="#0a7d1e" if r["favourable"] else "#b3261e")
    bullets(fig, 0.60, 0.36, [
        f"To hit c.£2.0bn nFCF, H2 must deliver £{bva['normalised_fcf']['h2_required_mid']:,.0f}m",
        f"Capex must fall to £{bva['capex']['h2_required_mid']:,.0f}m in H2 (H1: £{bva['capex']['h1_actual']:,.0f}m)",
        "Pension deficit payments (£780m in H1) sit below",
        "   nFCF by BT's definition (glossary, FY26 release p.11)",
    ], size=10.5, gap=0.05)
    figs.append(fig)

    # 4 Re-presentation
    fig = _slide("The £1.9bn 'guidance cut' is a change of basis",
                 "FY27 revenue guidance: May 2026 (with International) vs Nov 2026 (continuing), midpoints, £m")
    rev = [r for r in model["representation"]["rows"] if r["metric"] == "adj_revenue"][0]
    steps = [
        {"label": "May 2026 guidance (mid)", "value": (rev["may_low"] + rev["may_high"]) / 2, "type": "total"},
        {"label": "International → discontinued\n(H1 FY27 run-rate, derived)", "value": rev["international_proxy"], "type": "delta"},
        {"label": "Other changes (unexplained)", "value": rev["unexplained_after_mapping"], "type": "delta"},
        {"label": "Nov 2026 guidance (mid)", "value": (rev["nov_low"] + rev["nov_high"]) / 2, "type": "total"},
    ]
    ax = fig.add_axes([0.06, 0.2, 0.45, 0.58])
    waterfall(ax, steps, "Revenue guidance bridge")
    bullets(fig, 0.56, 0.74, [
        "International moved to discontinued operations after the",
        "   June 2026 agreement to form a 50:50 JV with Verizon",
        "Comparatives re-presented: Consumer, Business, Openreach, Other",
        "EBITDA guidance moved £0.1bn: International EBITDA is small",
        "TalkTalk (bought 5 Oct 2026) is not consolidated under a CMA",
        "   order; c.£400m FY27 cash impact, outside guidance",
        "A mapping table stops a false £1.9bn 'miss' in the pack",
    ], size=10.5, gap=0.06)
    figs.append(fig)

    # 5 FTTP
    fx = model["fttp"]
    fig = _slide("Full fibre: 24.1m premises passed, 41% take-up",
                 "Return per premise passed under base / bull / bear assumptions (assumptions, not BT disclosures)")
    ax = fig.add_axes([0.06, 0.22, 0.38, 0.52])
    names = ["bear", "base", "bull"]
    vals = [fx["scenarios"][n]["npv_per_premise"] for n in names]
    ax.bar(names, vals, color=[DOWN if v < 0 else UP for v in vals], width=0.5)
    for i, v in enumerate(vals):
        ax.annotate(gbp(v), (i, v), xytext=(0, 4 if v >= 0 else -14), textcoords="offset points", ha="center")
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_title("NPV per premise passed (£)", loc="left", fontweight="bold")
    ax.yaxis.grid(True, color=GRID)
    ax2 = fig.add_axes([0.53, 0.22, 0.42, 0.52])
    g = fx["sensitivity"]
    im = ax2.imshow(g["npv"], cmap="RdBu", vmin=-600, vmax=600, aspect="auto")
    ax2.set_xticks(range(len(g["build_costs"])))
    ax2.set_xticklabels([f"£{b:.0f}" for b in g["build_costs"]])
    ax2.set_yticks(range(len(g["takeups"])))
    ax2.set_yticklabels([f"{t:.0%}" for t in g["takeups"]])
    ax2.set_xlabel("Build cost per premise")
    ax2.set_ylabel("Terminal take-up")
    for i, row in enumerate(g["npv"]):
        for j, v in enumerate(row):
            ax2.text(j, i, f"{v:,.0f}", ha="center", va="center", fontsize=8.5, color=INK)
    ax2.set_title("Base-case NPV per premise (£): take-up × build cost", loc="left", fontweight="bold")
    base = fx["scenarios"]["base"]
    fig.text(0.06, 0.12, f"Base: IRR {base['irr']:.1%} vs {base['inputs']['discount_rate']:.0%} discount rate; payback "
             f"{base['payback_years']:.1f} years. Openreach FY26 capex ÷ premises built = £{fx['naive_capex_per_premise']:,.0f} "
             "(upper bound: includes connections and maintenance).", fontsize=10, color=INK)
    fig.colorbar(im, ax=ax2, fraction=0.03)
    figs.append(fig)

    # 6 Forecast + controls
    fig = _slide("Forecast lands inside guidance; capex flag for H2",
                 "Driver forecast, continuing operations, excludes TalkTalk (£m)")
    ax = fig.add_axes([0.06, 0.2, 0.5, 0.58])
    fc = model["forecast"]
    years = [y["year"] for y in fc["base"]["years"]]
    for name, col in (("bear", S2), ("base", S1), ("bull", S3)):
        ys = [y["normalised_fcf"] for y in fc[name]["years"]]
        ax.plot(years, ys, marker="o", lw=2, color=col, label=name)
        ax.annotate(f"{name} £{ys[-1]:,.0f}m", (2, ys[-1]), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9)
    ax.axhline(3000, color=MUTED, ls="--", lw=1)
    ax.text(0, 3030, "c.£3.0bn by end of decade (BT outlook)", fontsize=8.5, color=MUTED)
    ax.set_title("Normalised FCF by scenario", loc="left", fontweight="bold")
    ax.yaxis.grid(True, color=GRID)
    ax.legend(frameon=False, loc="lower right")
    cs = model["controls_summary"]
    fig.text(0.62, 0.76, f"Controls: {cs['pass']} pass · {cs['warn']} flag · {cs['fail']} fail", fontsize=13, fontweight="bold")
    flagged = [c for c in model["controls"] if c["status"] != "pass"]
    lines = [f"{c['id']}: {c['detail']}" for c in flagged] or ["All checks green"]
    bullets(fig, 0.62, 0.70, lines, size=9.5, gap=0.05)
    bullets(fig, 0.62, 0.52, ["Risks: Business nFCF turned negative (−£25m)",
                              "TalkTalk integration once the CMA order lifts",
                              "Take-up 41% vs 51% UK market (Ofcom)",
                              "Build cost inflation on the rural tail"], size=10, gap=0.05)
    figs.append(fig)

    pngs = []
    with PdfPages(out_pdf) as pdf:
        for i, f in enumerate(figs, start=1):
            pdf.savefig(f)
            p = png_dir / f"slide_{i}.png"
            f.savefig(p, dpi=110)
            pngs.append(p)
            plt.close(f)
    return pngs
