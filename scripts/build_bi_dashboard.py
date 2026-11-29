"""Phase 1-BI · Sales & Demand Intelligence (SDI) BI dashboard, generated as code.

Reads ONLY the BI semantic layer (schema `bi`, sql/bi/50_bi_semantic_layer.sql), which sits on the
pre-aggregated materialized views refreshed by Airflow (sdi_05) after every refresh. So every refresh
(R1, R2, R3, R4 ...) automatically shows up here: new month on every trend, bigger totals, new
"data as of" month and a new bar in the refresh-evidence band.

Layout follows a Z/F pattern (professor's guidance):
  header + "data as of"  ->  6 headline KPIs  ->  ① channels & margin  ->  ② warehouses
  ->  ③ hospital forecast vs actual & unfulfilled demand  ->  ④ fast vs slow movers  ->  ⑤ refresh evidence
Colour: light blue (low) -> navy (high) for volumes/money; light -> deep orange only for problems
(unfulfilled demand, stockouts, slow movers). Same meaning = same colour everywhere.

Run:  python scripts/build_bi_dashboard.py   -> grafana/dashboards/10_bi_sales_demand.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_grafana_dashboards as g  # noqa: E402  (re-use the same visual system and panel builders)
from build_grafana_dashboards import (AMBER, AMBER_RAMP, DS, NAVY, OUT, RED, SAGE, TEAL, TEAL_RAMP,  # noqa: E402
                                      _p, columns, donut, grid, hbars, header, section, target)

g._id = 0
LIGHT, MID = "#C2DCEC", "#5F93BE"
CHANNEL_COLORS = {"Retail Pharmacy": NAVY, "Hospital Pharmacy": MID, "E-commerce": AMBER}

# Filters shared by every query ------------------------------------------------------------
SALES = "FROM bi.v_sales WHERE $__timeFilter(month) AND channel_name IN ($channel) AND disease_category IN ($category) AND warehouse_region IN ($region)"
DEMAND = "FROM bi.v_hospital_demand WHERE $__timeFilter(month) AND disease_category IN ($category) AND hospital_region IN ($region)"
STOCK = "FROM bi.v_warehouse_stock WHERE $__timeFilter(month) AND disease_category IN ($category) AND warehouse_region IN ($region)"


def var(name, label, sql) -> dict:
    return {"name": name, "label": label, "type": "query", "datasource": DS, "query": sql, "definition": sql,
            "multi": True, "includeAll": True, "current": {"selected": True, "text": ["All"], "value": ["$__all"]},
            "refresh": 2, "sort": 1}


def trend_kpi(title, sql, x, y, color=NAVY, unit="short", desc="", w=4, h=4):
    """KPI card = total of the selected period + a sparkline of the real monthly values."""
    return _p("stat", title, x, y, w, h, desc,
              fieldConfig={"defaults": {"unit": unit, "decimals": 1 if unit.startswith("currency") else 0,
                                        "color": {"mode": "fixed", "fixedColor": color}}, "overrides": []},
              options={"colorMode": "value", "graphMode": "area", "justifyMode": "center", "textMode": "value",
                       "wideLayout": True, "showPercentChange": False,
                       "reduceOptions": {"calcs": ["sum"], "fields": "", "values": False}},
              targets=[target(sql, "time_series")])


def ratio_kpi(title, sql, x, y, steps, unit="percent", desc="", w=4, h=4, decimals=1):
    return _p("stat", title, x, y, w, h, desc,
              fieldConfig={"defaults": {"unit": unit, "decimals": decimals, "color": {"mode": "thresholds"},
                                        "thresholds": {"mode": "absolute", "steps": steps}}, "overrides": []},
              options={"colorMode": "value", "graphMode": "none", "justifyMode": "center", "textMode": "value",
                       "wideLayout": True, "showPercentChange": False,
                       "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}},
              targets=[target(sql)])


def stacked_months(title, sql, x, y, w, h, colors, unit="currencyUSD", desc=""):
    """Monthly stacked bars (one real value per month and series - no interpolation, no fake points)."""
    ov = [{"matcher": {"id": "byName", "options": n},
           "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]} for n, c in colors.items()]
    custom = {"drawStyle": "bars", "barAlignment": 0, "fillOpacity": 85, "lineWidth": 1, "gradientMode": "none",
              "stacking": {"mode": "normal", "group": "A"}, "showPoints": "never", "axisGridShow": True}
    return _p("timeseries", title, x, y, w, h, desc,
              fieldConfig={"defaults": {"unit": unit, "decimals": 0, "custom": custom,
                                        "color": {"mode": "fixed", "fixedColor": TEAL}}, "overrides": ov},
              options={"legend": {"showLegend": True, "displayMode": "list", "placement": "bottom"},
                       "tooltip": {"mode": "multi", "sort": "desc"}},
              targets=[target(sql, "time_series")])


def lines(title, sql, x, y, w, h, colors, unit="short", desc="", dashed=()):
    ov = []
    for n, c in colors.items():
        props = [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]
        if n in dashed:
            props.append({"id": "custom.lineStyle", "value": {"fill": "dash", "dash": [8, 6]}})
            props.append({"id": "custom.fillOpacity", "value": 0})
        ov.append({"matcher": {"id": "byName", "options": n}, "properties": props})
    custom = {"drawStyle": "line", "lineWidth": 2, "fillOpacity": 10, "gradientMode": "opacity",
              "lineInterpolation": "linear", "showPoints": "always", "pointSize": 4, "spanNulls": False}
    return _p("timeseries", title, x, y, w, h, desc,
              fieldConfig={"defaults": {"unit": unit, "decimals": 0, "custom": custom,
                                        "color": {"mode": "fixed", "fixedColor": TEAL}}, "overrides": ov},
              options={"legend": {"showLegend": True, "displayMode": "list", "placement": "bottom"},
                       "tooltip": {"mode": "multi"}},
              targets=[target(sql, "time_series")])


GOOD_HIGH_PCT = lambda a, b: [{"color": RED, "value": None}, {"color": AMBER, "value": a}, {"color": SAGE, "value": b}]  # noqa: E731

# ------------------------------------------------------------------------------- panels
panels = [
    header("Sales & Demand Intelligence · BI dashboard",
           "Phase 1 data mart: retail, hospital-pharmacy and e-commerce sales, hospital demand and the warehouses that serve them. "
           "Refreshed automatically by Airflow after every data refresh.",
           "① Which channels earn the most?  ② Which warehouses carry the demand?  ③ Are hospitals getting what they need?  "
           "④ What sells fast or slow?  ⑤ What did each refresh add?"),
    _p("stat", "Data as of (latest refresh)", 18, 0, 6, 3, "Latest sales month in the warehouse and the refresh that loaded it",
       fieldConfig={"defaults": {"color": {"mode": "fixed", "fixedColor": NAVY}}, "overrides": []},
       options={"colorMode": "value", "graphMode": "none", "justifyMode": "center", "textMode": "value",
                "reduceOptions": {"calcs": ["lastNotNull"], "fields": "/^label$/", "values": False}},
       targets=[target("""
SELECT to_char(max(month), 'Mon YYYY') || '  ·  ' ||
       COALESCE((SELECT refresh_id FROM ops.refresh_log WHERE status = 'SUCCESS' ORDER BY finished_at DESC LIMIT 1), '') AS label
FROM bi.v_sales""")]),

    # ---- headline KPIs (Z-pattern: left to right, most important first)
    trend_kpi("$ Net revenue", f"SELECT month AS time, sum(net_sales) AS \"Net revenue\" {SALES} GROUP BY 1 ORDER BY 1",
              0, 3, NAVY, "currencyUSD", "Net sales after discounts for the selected period; sparkline = real monthly values"),
    ratio_kpi("% Gross margin", f"SELECT round(100 * sum(gross_margin) / NULLIF(sum(net_sales), 0), 1) AS v {SALES}",
              4, 3, GOOD_HIGH_PCT(20, 23), desc="Gross margin ÷ net revenue"),
    trend_kpi("▣ Units sold (packs)", f"SELECT month AS time, sum(units) AS \"Units\" {SALES} GROUP BY 1 ORDER BY 1",
              8, 3, TEAL, "short", "Packs sold across all channels"),
    ratio_kpi("◎ Hospital forecast accuracy", f"SELECT round(100 * (1 - sum(abs_forecast_error)::numeric / NULLIF(sum(consumed), 0)), 1) AS v {DEMAND}",
              12, 3, GOOD_HIGH_PCT(70, 85), desc="1 − Σ|forecast − consumed| ÷ Σ consumed (weighted absolute % error), hospital × medicine × month"),
    trend_kpi("⚠ Unfulfilled hospital demand", f"SELECT month AS time, sum(unfulfilled) AS \"Unfulfilled packs\" {DEMAND} GROUP BY 1 ORDER BY 1",
              16, 3, AMBER, "short", "Packs hospitals needed but did not receive"),
    ratio_kpi("✚ Hospital fill rate", f"SELECT round(100.0 * sum(received) / NULLIF(sum(requested), 0), 1) AS v {DEMAND}",
              20, 3, GOOD_HIGH_PCT(90, 95), desc="Packs received ÷ packs requested by hospitals"),

    # ---- ① channels
    section("① Which channels earn the most?  ·  Channel revenue split & gross margin (Retail vs Hospital vs E-commerce)", 7),
    stacked_months("Net revenue per month by channel", f"""
SELECT month AS time, channel_name AS metric, sum(net_sales) AS value {SALES} GROUP BY 1, 2 ORDER BY 1""",
                   0, 8, 10, 9, CHANNEL_COLORS, desc="Stacked monthly bars: seasonality (January peaks) and channel mix over time"),
    donut("Revenue share by channel", f"SELECT channel_name, round(sum(net_sales)) AS \"Net revenue\" {SALES} GROUP BY 1 ORDER BY 2 DESC",
          10, 8, 6, 9, "currencyUSD", colors=CHANNEL_COLORS),
    grid("Channel scorecard", f"""
SELECT channel_name AS "Channel", round(sum(net_sales)) AS "Net revenue",
       round(100 * sum(gross_margin) / NULLIF(sum(net_sales), 0), 1) AS "Margin %",
       round(sum(net_sales) / NULLIF(sum(txn_count), 0), 2) AS "Avg basket $",
       round(100 * sum(discount) / NULLIF(sum(gross_sales), 0), 1) AS "Discount %"
{SALES} GROUP BY 1 ORDER BY 2 DESC""", 16, 8, 8, 9, teal_cols=("Net revenue",),
         units={"Net revenue": "currencyUSD", "Avg basket $": "currencyUSD"},
         widths={"Channel": 130, "Net revenue": 95, "Margin %": 75, "Avg basket $": 90, "Discount %": 80}),

    # ---- ② warehouses (professor: warehouse is important for every dashboard)
    section("② Which warehouses carry the demand?  ·  Revenue served, stock cover and stock health per distribution centre", 17),
    hbars("Net revenue fulfilled by each warehouse", f"""
SELECT warehouse_name, round(sum(net_sales)) AS "Net revenue" {SALES} AND warehouse_name <> 'Unknown' GROUP BY 1 ORDER BY 2 DESC""",
          0, 18, 8, 9, "currencyUSD", "Which DC ships the sales that generate revenue (light = low, navy = high)"),
    grid("Warehouse performance matrix", f"""
WITH s AS (SELECT warehouse_name, sum(net_sales) AS rev, sum(units) AS units,
                  count(DISTINCT month) AS months {SALES} GROUP BY 1),
     k AS (SELECT warehouse_name, max(warehouse_region) AS region, max(total_capacity_packs) AS cap,
                  sum(avg_daily_stock) / NULLIF(count(DISTINCT month), 0) AS avg_stock,
                  sum(shipped_qty) / NULLIF(count(DISTINCT month) * 30.4, 0) AS shipped_per_day,
                  100.0 * sum(stockout_lot_days) / NULLIF(sum(snapshot_rows), 0) AS stockout_pct,
                  100.0 * sum(near_expiry_lot_days) / NULLIF(sum(snapshot_rows), 0) AS near_exp_pct
           {STOCK} GROUP BY 1)
SELECT k.warehouse_name AS "Warehouse", k.region AS "Region", round(s.rev) AS "Net revenue served",
       s.units AS "Units sold", round(k.avg_stock) AS "Avg stock (packs)",
       round(k.avg_stock / NULLIF(k.shipped_per_day, 0)) AS "Days of cover",
       round(100 * k.avg_stock / NULLIF(k.cap, 0), 1) AS "Capacity used %",
       round(k.stockout_pct, 2) AS "Stockout lot-days %", round(k.near_exp_pct, 1) AS "Near-expiry %"
FROM k LEFT JOIN s USING (warehouse_name) ORDER BY 3 DESC NULLS LAST""", 8, 18, 16, 9,
         teal_cols=("Net revenue served", "Avg stock (packs)", "Days of cover"),
         amber_cols=("Stockout lot-days %", "Near-expiry %"), bar_cols=("Capacity used %",),
         units={"Net revenue served": "currencyUSD"}, widths={"Warehouse": 210, "Region": 90},
         desc="Days of cover = average stock ÷ average packs shipped per day (all outbound). Orange columns = problems."),

    # ---- ③ hospitals
    section("③ Are hospitals getting what they need?  ·  Forecast vs actual consumption & unfulfilled demand", 27),
    lines("Hospital forecast vs actual consumption (packs / month)", f"""
SELECT month AS time, sum(forecast) AS "Forecast", sum(consumed) AS "Actual consumption",
       sum(unfulfilled) AS "Unfulfilled" {DEMAND} GROUP BY 1 ORDER BY 1""", 0, 28, 12, 9,
          {"Forecast": MID, "Actual consumption": NAVY, "Unfulfilled": AMBER}, dashed=("Forecast",),
          desc="Dashed = forecast. The gap between the lines is forecast error; orange = demand not met"),
    hbars("Forecast ÷ actual ratio by disease area", f"""
SELECT disease_category, round(sum(forecast)::numeric / NULLIF(sum(consumed), 0), 3) AS "Forecast ÷ actual"
{DEMAND} GROUP BY 1 ORDER BY 2 DESC""", 12, 28, 6, 9, "none", decimals=2, mx=1.5, top=True,
          thresholds=[{"color": AMBER, "value": None}, {"color": NAVY, "value": 0.95}, {"color": AMBER, "value": 1.05}],
          desc="1.00 = perfect. Navy = within ±5%; orange = over- or under-forecast"),
    hbars("Unfulfilled demand by disease area (packs)", f"""
SELECT disease_category, sum(unfulfilled) AS "Unfulfilled packs" {DEMAND} GROUP BY 1 ORDER BY 2 DESC""",
          18, 28, 6, 9, colors=AMBER_RAMP, top=True, desc="Where patients are most often left short"),
    grid("Hospital scorecard", f"""
SELECT hospital AS "Hospital", max(hospital_type) AS "Type", max(hospital_region) AS "Region",
       sum(forecast) AS "Forecast", sum(consumed) AS "Consumed",
       round(sum(forecast)::numeric / NULLIF(sum(consumed), 0), 2) AS "Forecast ÷ actual",
       sum(unfulfilled) AS "Unfulfilled packs", round(100.0 * sum(unfulfilled) / NULLIF(sum(requested), 0), 1) AS "Unfulfilled %",
       round(100.0 * sum(received) / NULLIF(sum(requested), 0), 1) AS "Fill rate %",
       sum(stockout_days) AS "Stockout days"
{DEMAND} GROUP BY 1 ORDER BY "Unfulfilled packs" DESC""", 0, 37, 24, 9,
         teal_cols=("Consumed", "Fill rate %"), amber_cols=("Unfulfilled packs", "Unfulfilled %", "Stockout days"),
         bar_cols=("Forecast",), widths={"Hospital": 260, "Type": 190, "Region": 90},
         desc="Sorted by unfulfilled demand: the hospitals at the top need attention first"),

    # ---- ④ movers
    section("④ What sells fast and what doesn't?  ·  Top 10 fast-moving vs slow-moving medicines by therapeutic class", 46),
    hbars("Top 10 fast movers (packs sold)", f"""
SELECT brand_name || '  ·  ' || therapeutic_class AS medicine, sum(units) AS "Packs" {SALES}
GROUP BY 1 ORDER BY 2 DESC LIMIT 10""", 0, 47, 8, 12, top=True, desc="Highest unit velocity: keep these always in stock"),
    hbars("Bottom 10 slow movers (packs sold)", f"""
SELECT brand_name || '  ·  ' || therapeutic_class AS medicine, sum(units) AS "Packs" {SALES}
GROUP BY 1 HAVING sum(units) > 0 ORDER BY 2 ASC LIMIT 10""", 8, 47, 8, 12, colors=list(reversed(AMBER_RAMP)), top=True,
          desc="Lowest velocity: candidates for smaller orders (overstock / expiry risk). Darker orange = slower"),
    grid("Packs sold: disease area × channel", f"""
SELECT disease_category AS "Disease area",
       sum(units) FILTER (WHERE channel_name = 'Retail Pharmacy') AS "Retail",
       sum(units) FILTER (WHERE channel_name = 'Hospital Pharmacy') AS "Hospital",
       sum(units) FILTER (WHERE channel_name = 'E-commerce') AS "E-com"
{SALES} GROUP BY 1 ORDER BY 2 DESC NULLS LAST""", 16, 47, 8, 12, teal_cols=("Retail", "Hospital", "E-com"),
         widths={"Disease area": 190, "Retail": 75, "Hospital": 75, "E-com": 75}, desc="Heat map: darker = more packs"),

    # ---- ⑤ refresh evidence
    section("⑤ What did each refresh add?  ·  Proof that the data mart and this dashboard refresh automatically", 59),
    columns("Net revenue added by each refresh", """
SELECT refresh_id || ' · ' || data_period AS refresh, round(net_sales) AS "Net revenue added"
FROM bi.v_refresh_contribution WHERE refresh_id <> 'R0' ORDER BY refresh_id""", 0, 60, 11, 9, "currencyUSD",
            xfield="refresh", colors={"Net revenue added": NAVY},
            desc="R0 (2023-2025 history) is excluded so the monthly refreshes stay readable"),
    grid("Refresh log (BI view)", """
SELECT refresh_id AS "Refresh", data_period AS "Data period", sales_txns AS "Sales transactions",
       units AS "Packs", round(net_sales) AS "Net revenue", to_char(finished_at, 'DD Mon HH24:MI') AS "Completed"
FROM bi.v_refresh_contribution ORDER BY refresh_id""", 11, 60, 13, 9, bar_cols=("Sales transactions",),
         units={"Net revenue": "currencyUSD"}, widths={"Refresh": 70, "Data period": 140}),
]

# ---- readability fixes (checked in the live dashboard) ----------------------------------------
for _p_ in panels:
    if _p_["type"] == "bargauge" and _p_["options"].get("namePlacement") == "top":
        # name above the bar, value in normal text colour so light bars stay readable, enough height per row
        _p_["options"].update({"valueMode": "text", "minVizHeight": 28, "maxVizHeight": 36,
                               "text": {"titleSize": 11, "valueSize": 12}})
    if _p_["type"] == "piechart":
        # labels inside a small donut overflow: show % in the legend under the donut instead
        _p_["options"].update({"displayLabels": [],
                               "legend": {"showLegend": True, "displayMode": "table", "placement": "bottom",
                                          "values": ["percent", "value"]}})
    if _p_["type"] == "barchart":
        _p_["options"]["xTickLabelRotation"] = 0

dashboard = {
    "uid": "bi-sdi", "title": "BI · Sales & Demand Intelligence", "tags": ["pharma-dwh", "bi", "phase-1"],
    "description": "Phase 1-BI dashboard of the SDI data mart (channel revenue & margin, warehouses, hospital forecast "
                   "vs actual, fast/slow movers, refresh evidence).",
    "timezone": "browser", "schemaVersion": 39, "version": 1, "editable": True, "graphTooltip": 1, "refresh": "30s",
    "time": {"from": "2023-01-01T00:00:00.000Z", "to": "now"}, "fiscalYearStartMonth": 0,
    "templating": {"list": [
        var("channel", "Channel", "SELECT DISTINCT channel_name FROM bi.v_sales ORDER BY 1"),
        var("category", "Disease area", "SELECT DISTINCT disease_category FROM bi.v_sales ORDER BY 1"),
        var("region", "Region", "SELECT DISTINCT warehouse_region FROM bi.v_sales WHERE warehouse_region <> 'Unknown' ORDER BY 1"),
    ]},
    "panels": panels,
    "links": [{"title": "Reset filters", "type": "link", "url": "/d/bi-sdi", "icon": "sync", "targetBlank": False,
               "keepTime": False, "includeVars": False, "tooltip": "Clear all filters and show 2023 to today"},
              {"title": "Data-engineering dashboards", "type": "dashboards", "tags": ["data-engineering"],
               "asDropdown": True, "keepTime": False, "includeVars": False}],
}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "10_bi_sales_demand.json"
    p.write_text(json.dumps(dashboard, indent=2, ensure_ascii=False), encoding="utf-8")
    print("written", p.name, len(panels), "panels")
