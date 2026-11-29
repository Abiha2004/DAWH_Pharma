"""Figures for Phase.1.BI.Report, rendered from the BI semantic layer (same SQL/data as the Grafana BI dashboard).

    DWH_DB_BACKEND=psql python scripts/make_bi_report_figures.py   -> docs/img/bi_*.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.common import db  # noqa: E402

OUT = ROOT / "docs" / "img"
NAVY, MID, LIGHT, ORANGE, DORANGE, GREY = "#1A3A5E", "#5F93BE", "#C2DCEC", "#FF9300", "#C76F00", "#8FA3B8"
RAMP = ["#C2DCEC", "#93BCD9", "#5F93BE", "#356895", "#1A3A5E"]
ORAMP = ["#FFE7C2", "#FFD08A", "#FFB852", "#FF9300", "#C76F00"]
CH = {"Retail Pharmacy": NAVY, "Hospital Pharmacy": MID, "E-commerce": ORANGE}
plt.rcParams.update({"font.family": "Inter", "font.size": 8.5, "axes.edgecolor": "#D5DCE3", "axes.labelcolor": "#4A5A6A",
                     "xtick.color": "#4A5A6A", "ytick.color": "#4A5A6A", "axes.titlesize": 10, "axes.titleweight": "bold",
                     "axes.titlecolor": NAVY, "axes.titlelocation": "left", "axes.grid": True, "grid.color": "#E8EDF2",
                     "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
                     "legend.frameon": False, "figure.dpi": 200})
q = db.fetch_df


def grad(values, ramp=RAMP):
    lo, hi = min(values), max(values)
    return [ramp[min(4, int(4 * (v - lo) / (hi - lo + 1e-9) + 0.5))] for v in values]


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", name)


def money(v):
    return f"${v / 1e6:.2f}M" if v >= 1e6 else f"${v / 1e3:.0f}k"


# ------------------------------------------------------------------ 1. architecture / refresh flow
fig, ax = plt.subplots(figsize=(10.5, 2.4))
ax.axis("off")
ax.set_xlim(0, 100)
ax.set_ylim(0, 24)
boxes = [(1, "7 CSV sources\n+ sales stream", GREY), (17, "Airflow\nsdi_00 → sdi_04\n(generate, ingest,\nvalidate, gold)", MID),
         (35, "Gold star schema\n3 facts · SCD2 dims\n(dwh)", NAVY), (53, "Materialized views\n(mart.mv_*)\nrefreshed by sdi_05\n(CONCURRENTLY)", NAVY),
         (71, "BI semantic layer\n(schema bi)\n4 business views", MID),
         (88, "Grafana BI\ndashboard\nauto-refresh\n30 s", ORANGE)]
for x, t, c in boxes:
    w = 11 if x == 88 else 15
    ax.add_patch(FancyBboxPatch((x, 5), w, 15, boxstyle="round,pad=0.3,rounding_size=1.2", fc=c, ec="none"))
    ax.text(x + w / 2, 12.5, t, ha="center", va="center", color="white", fontsize=6.3, weight="bold", linespacing=1.2)
for x in (16.3, 32.3, 50.3, 68.3, 86.3):
    ax.annotate("", (x + 0.9, 12.5), (x - 0.4, 12.5), arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.4))
ax.annotate("", (24, 3.2), (93.5, 3.2), arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=1.2, ls="--"))
ax.text(59, 0.6, "Trigger next refresh (R3 → Mar 2026, R4 → Apr 2026): new data flows end-to-end, dashboard updates itself",
        ha="center", fontsize=7.3, color=DORANGE, style="italic")
save(fig, "bi_architecture.png")

# ------------------------------------------------------------------ 2. KPI strip + channels
s = q("SELECT to_char(month,'YYYY-MM') AS m, channel_name, sum(net_sales) AS v FROM bi.v_sales GROUP BY 1,2 ORDER BY 1")
piv = s.pivot(index="m", columns="channel_name", values="v").fillna(0)[list(CH)]
k = q("""SELECT sum(net_sales) rev, 100*sum(gross_margin)/sum(net_sales) gm, sum(units) units FROM bi.v_sales""").iloc[0]
h = q("""SELECT 100*(1-sum(abs_forecast_error)::numeric/sum(consumed)) acc, sum(unfulfilled) unf,
                100.0*sum(received)/sum(requested) fill FROM bi.v_hospital_demand""").iloc[0]
asof = q("SELECT to_char(max(month),'Mon YYYY') FROM bi.v_sales").iat[0, 0]
fig = plt.figure(figsize=(9.6, 4.6))
kp = [("Net revenue", money(float(k.rev)), NAVY), ("Gross margin", f"{float(k.gm):.1f}%", NAVY), ("Units sold", f"{int(k.units):,}", MID),
      ("Forecast accuracy", f"{float(h.acc):.1f}%", NAVY), ("Unfulfilled packs", f"{int(h.unf):,}", ORANGE), ("Hospital fill rate", f"{float(h.fill):.1f}%", ORANGE)]
for i, (t, v, c) in enumerate(kp):
    a = fig.add_axes([0.005 + i * 0.166, 0.80, 0.156, 0.17])
    a.axis("off")
    a.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.06", fc="white", ec="#D5DCE3", transform=a.transAxes))
    a.text(0.07, 0.75, t, fontsize=7.5, color="#4A5A6A", transform=a.transAxes)
    a.text(0.5, 0.3, v, fontsize=14, color=c, weight="bold", ha="center", transform=a.transAxes)
fig.text(0.005, 0.995, f"KPI row and section ① as shown on the BI dashboard  ·  data as of {asof}", fontsize=8, color="#4A5A6A", va="top")
ax = fig.add_axes([0.04, 0.08, 0.55, 0.62])
bottom = None
xs = range(len(piv))
import numpy as np  # noqa: E402
bottom = np.zeros(len(piv))
for c in CH:
    ax.bar(xs, piv[c] / 1e3, bottom=bottom, color=CH[c], width=0.8, label=c)
    bottom += piv[c].values / 1e3
ax.set_xticks(list(xs)[::3], [m for m in piv.index][::3], rotation=45, fontsize=6.5)
ax.set_ylabel("net revenue, $ thousand")
ax.set_title("Net revenue per month by channel")
ax.legend(ncol=3, loc="upper left", fontsize=7)
ax.grid(axis="x", visible=False)
ax2 = fig.add_axes([0.66, 0.08, 0.33, 0.62])
tot = piv.sum()
ax2.pie(tot.values, colors=[CH[c] for c in tot.index], startangle=90, counterclock=False,
        wedgeprops=dict(width=0.38, edgecolor="white"), autopct="%1.0f%%", pctdistance=0.8,
        textprops=dict(color="white", fontsize=8, weight="bold"))
ax2.set_title("Revenue share by channel", loc="center")
save(fig, "bi_kpis_channels.png")

# ------------------------------------------------------------------ 3. warehouses
w = q("""WITH s AS (SELECT warehouse_name, sum(net_sales) rev FROM bi.v_sales WHERE warehouse_name<>'Unknown' GROUP BY 1),
              k AS (SELECT warehouse_name, sum(avg_daily_stock)/count(DISTINCT month) st,
                           sum(shipped_qty)/(count(DISTINCT month)*30.4) shp, max(total_capacity_packs) cap,
                           100.0*sum(stockout_lot_days)/sum(snapshot_rows) so, 100.0*sum(near_expiry_lot_days)/sum(snapshot_rows) ne
                    FROM bi.v_warehouse_stock GROUP BY 1)
         SELECT s.warehouse_name, s.rev, k.st/k.shp AS cover, 100*k.st/k.cap AS used, k.so, k.ne FROM s JOIN k USING (warehouse_name)
         ORDER BY rev DESC""")
fig, axs = plt.subplots(1, 3, figsize=(9.6, 2.6), gridspec_kw={"width_ratios": [1.5, 1, 1]})
names = [n.replace(" Distribution Center", " DC") for n in w.warehouse_name]
for a, col, ttl, ramp, fmt in ((axs[0], "rev", "Net revenue fulfilled by warehouse", RAMP, money),
                                (axs[1], "cover", "Days of cover", RAMP, lambda v: f"{v:.0f} d"),
                                (axs[2], "ne", "Near-expiry lot-days %", ORAMP, lambda v: f"{v:.1f}%")):
    vals = [float(v) for v in w[col]]
    a.barh(range(len(vals)), vals, color=grad(vals, ramp), height=0.65)
    a.set_yticks(range(len(vals)), names if a is axs[0] else [""] * len(vals), fontsize=7)
    a.invert_yaxis()
    a.set_title(ttl, fontsize=9)
    a.grid(axis="y", visible=False)
    a.set_xticks([])
    for i, v in enumerate(vals):
        a.text(v, i, " " + fmt(v), va="center", fontsize=6.8, color=NAVY)
    a.set_xlim(0, max(vals) * 1.3)
save(fig, "bi_warehouses.png")

# ------------------------------------------------------------------ 4. hospitals
m = q("""SELECT to_char(month, 'YYYY-MM') AS month, sum(forecast) f, sum(consumed) c, sum(unfulfilled) u FROM bi.v_hospital_demand GROUP BY 1 ORDER BY 1""")
d = q("""SELECT disease_category, sum(forecast)::numeric/sum(consumed) r, sum(unfulfilled) u FROM bi.v_hospital_demand GROUP BY 1 ORDER BY u DESC""")
fig, axs = plt.subplots(1, 2, figsize=(10.5, 2.9), gridspec_kw={"width_ratios": [1.6, 1], "wspace": 0.75})
a = axs[0]
X = list(range(len(m)))
a2 = a.twinx()
a2.bar(X, [float(v) for v in m.u], width=0.7, color=ORANGE, alpha=0.45, label="Unfulfilled (right axis)")
a.set_zorder(a2.get_zorder() + 1)
a.patch.set_visible(False)
a.plot(X, [float(v) / 1e3 for v in m.f], color=MID, ls="--", lw=1.6, label="Forecast")
a.plot(X, [float(v) / 1e3 for v in m.c], color=NAVY, lw=1.8, marker="o", ms=2.5, label="Actual consumption")
a.set_xticks(X[::4], list(m.month)[::4], rotation=45, fontsize=6.5)
a2.set_ylabel("unfulfilled packs", color=DORANGE)
a2.spines["right"].set_visible(True)
a2.grid(False)
a.set_ylabel("packs, thousand")
a.set_title("Hospital forecast vs actual consumption per month")
h1, l1 = a.get_legend_handles_labels()
h2, l2 = a2.get_legend_handles_labels()
a.legend(h1 + h2, l1 + l2, fontsize=6.8, loc="upper left", ncol=3, bbox_to_anchor=(0, -0.28))
a = axs[1]
vals = [float(v) for v in d.u]
a.barh(range(len(d)), vals, color=grad(vals, ORAMP), height=0.65)
a.set_yticks(range(len(d)), [c.replace(" and ", " & ").replace(" Conditions", "") for c in d.disease_category], fontsize=7)
a.invert_yaxis()
a.set_title("Unfulfilled demand by disease area", fontsize=9)
a.grid(axis="y", visible=False)
for i, (v, r) in enumerate(zip(vals, d.r)):
    a.text(v, i, f" {int(v):,}  (F÷A {float(r):.2f})", va="center", fontsize=6.5, color=NAVY)
a.set_xlim(0, max(vals) * 1.7)
a.set_xticks([])
save(fig, "bi_hospitals.png")

# ------------------------------------------------------------------ 5. movers
fast = q("SELECT brand_name||' · '||therapeutic_class n, sum(units) u FROM bi.v_sales GROUP BY 1 ORDER BY 2 DESC LIMIT 10")
slow = q("SELECT brand_name||' · '||therapeutic_class n, sum(units) u FROM bi.v_sales GROUP BY 1 HAVING sum(units)>0 ORDER BY 2 LIMIT 10")
fig, axs = plt.subplots(1, 2, figsize=(10.5, 2.9), gridspec_kw={"wspace": 1.05})
for a, df, ttl, ramp in ((axs[0], fast, "Top 10 fast movers (packs sold)", RAMP), (axs[1], slow, "Bottom 10 slow movers (packs sold)", ORAMP[::-1])):
    vals = [float(v) for v in df.u]
    a.barh(range(len(vals)), vals, color=grad(vals, ramp), height=0.65)
    a.set_yticks(range(len(vals)), list(df.n), fontsize=6.6)
    a.invert_yaxis()
    a.set_title(ttl, fontsize=9)
    a.grid(axis="y", visible=False)
    for i, v in enumerate(vals):
        a.text(v, i, f" {int(v):,}", va="center", fontsize=6.5, color=NAVY)
    a.set_xlim(0, max(vals) * 1.15)
    a.set_xticks([])
save(fig, "bi_movers.png")

# ------------------------------------------------------------------ 6. refresh evidence
ev = json.loads((ROOT / "docs" / "bi_refresh_evidence.json").read_text())
rc = q("SELECT refresh_id, data_period, net_sales FROM bi.v_refresh_contribution WHERE refresh_id <> 'R0' ORDER BY 1")
fig, axs = plt.subplots(1, 2, figsize=(9.6, 2.4))
a = axs[0]
vals = [float(v) for v in rc.net_sales]
a.bar(range(len(rc)), vals, color=[NAVY if r in ("R3", "R4") else LIGHT for r in rc.refresh_id], width=0.6)
a.set_xticks(range(len(rc)), [f"{r}\n{p}" for r, p in zip(rc.refresh_id, rc.data_period)], fontsize=7)
a.set_yscale("log")
a.set_title("Net revenue loaded by each refresh (log scale; R3, R4 = live BI demo)", fontsize=8.5)
for i, v in enumerate(vals):
    a.text(i, v * 1.1, money(v), ha="center", fontsize=7, color=NAVY)
a.set_yticks([])
a.grid(False)
a = axs[1]
labels = [e["label"].replace("after_", "after ") for e in ev]
rev = [float(e["net_revenue"]) / 1e6 for e in ev]
a.plot(labels, rev, color=NAVY, marker="o")
for x, v, e in zip(labels, rev, ev):
    a.text(x, v + 0.012, f"${v:.3f}M\n{e['data_as_of']}", ha="center", fontsize=7, color=NAVY)
a.set_ylim(min(rev) - 0.05, max(rev) + 0.08)
a.set_title("Total net revenue on the dashboard after each refresh", fontsize=8.5)
a.set_ylabel("$ million")
save(fig, "bi_refresh.png")
