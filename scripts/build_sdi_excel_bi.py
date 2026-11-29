"""Build docs/SDI.Excel.BI.xlsx - the complete BI workbook for the SDI data mart (Phase 1-BI).

Everything is pulled live from the BI semantic layer (schema `bi`) and the dashboard JSON, so
re-running after a refresh updates every number:

    DWH_DB_BACKEND=psql python scripts/build_sdi_excel_bi.py docs/SDI.Excel.BI.xlsx

Derived columns (shares, margins, deltas between refreshes) are real Excel formulas (green cells),
and every analysis sheet carries a native Excel chart built from its own cells.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_sdi_excel import (BOX, CENTER, F, FB, FLINK, GREEN, INPUT, LBLUE, LGREEN, PEACH, WRAP,  # noqa: E402
                             YELLOW, fresh_sheet, note, section, table, title)
from src.common import db  # noqa: E402

DASH = json.loads((ROOT / "grafana/dashboards/10_bi_sales_demand.json").read_text(encoding="utf-8"))
EVIDENCE = ROOT / "docs" / "bi_refresh_evidence.json"   # KPI snapshots captured before/after each refresh
NAVY_HEX, MID_HEX, ORANGE_HEX, LIGHT_HEX = "1A3A5E", "5F93BE", "FF9300", "C2DCEC"


def q(sql: str):
    return db.fetch_df(sql)


def rows(df):
    return [[None if (isinstance(v, float) and v != v) else (v.item() if hasattr(v, "item") else v) for v in r]
            for r in df.itertuples(index=False)]


def widths(ws, ws_widths):
    for j, w in enumerate(ws_widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w


def formula_col(ws, col: int, r0: int, r1: int, fmt: str, f):
    """Write an Excel formula into column `col` for rows r0..r1; f(row) -> formula string."""
    for r in range(r0, r1 + 1):
        c = ws.cell(r, col, f(r))
        c.fill, c.font, c.border, c.number_format = LGREEN, F, BOX, fmt


def style_chart(ch, title_txt, y_title=None, colors=(NAVY_HEX, MID_HEX, ORANGE_HEX, LIGHT_HEX)):
    ch.title, ch.style, ch.height, ch.width = title_txt, 10, 7.5, 16
    if y_title:
        ch.y_axis.title = y_title
    ch.legend.position = "b"
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    if isinstance(ch, BarChart):
        ch.y_axis.scaling.min = 0                      # bars always start at zero
        if ch.type == "bar":
            ch.x_axis.scaling.orientation = "maxMin"   # ranked lists read top-down
    for s, c in zip(ch.series, colors):
        s.graphicalProperties.solidFill = c
        s.graphicalProperties.line.solidFill = c
    return ch


# ---------------------------------------------------------------------------------- sheets
SHEETS = [
    ("1.SDI.Problem", "The business problem, stakeholders, decisions and the questions the BI dashboard answers"),
    ("2.KPI.Dictionary", "Every KPI on the dashboard: definition, formula, grain, thresholds and colour rule"),
    ("3.Dashboard.Design", "Panel-by-panel design: position (Z/F pattern), chart type and why, filters, colour"),
    ("4.Semantic.Layer", "BI views (schema bi) with every column and its lineage back to the gold star schema"),
    ("5.Filters", "Dashboard filters & interactions and which panels each one drives"),
    ("6.Panel.SQL", "The exact SQL behind every panel + measured execution time"),
    ("7.Channel.Analysis", "Channel revenue split & gross margin (Retail vs Hospital vs E-commerce) + monthly trend"),
    ("8.Warehouse.Analysis", "Revenue served, stock, days of cover and stock health per distribution centre"),
    ("9.Hospital.Analysis", "Hospital forecast vs actual consumption, unfulfilled demand, hospital scorecard"),
    ("10.Fast.Slow.Movers", "Top 10 fast-moving vs bottom 10 slow-moving medicines, disease area × channel"),
    ("11.Refresh.Evidence", "Headline KPIs before/after each refresh (R2 → R3 → R4) with Excel-formula deltas"),
    ("12.Insights.Actions", "What the dashboard tells management and the decision each insight supports"),
    ("13.Assumptions", "Assumptions and business rules behind the BI layer"),
    ("14.Demo.Refresh.Plan", "Step-by-step refresh demonstration (twice) and what changes on the dashboard"),
]


def build_cover(wb):
    ws = wb.active
    ws.title = "Cover"
    ws.sheet_properties.tabColor = "C00000"
    ws.sheet_view.showGridLines = False
    title(ws, "SDI.Excel.BI - Sales & Demand Intelligence (SDI) · Business Intelligence layer - Phase 1-BI", 6)
    r = table(ws, 3, ["Item", "Value"], [
        ["Course", "Data Analytics and Warehousing - Fall 2026"],
        ["Phase / milestone", "Phase 1-BI - SDI data mart implemented up to the BI layer, refreshed twice live (due 29 Nov 2026)"],
        ["BI tool", "Grafana 11 dashboard 'BI · Sales & Demand Intelligence' (uid bi-sdi), provisioned as code"],
        ["Data source", "PostgreSQL 16 - BI semantic layer (schema bi) on materialized views (schema mart) on the gold star schema (dwh)"],
        ["Refresh mechanism", "Airflow: sdi_00 generate → sdi_01 ingest → sdi_03 validate → sdi_04 gold → sdi_05 refresh MVs + BI layer"],
        ["GitHub repository", "https://github.com/Abiha2004/DAWH_Pharma"],
        ["BI demo video", "<paste BI video URL>"],
        ["Group", "Abiha Jawaid (36395) · Warisha Athar (36324)"],
    ])
    ws.cell(9, 2).hyperlink = "https://github.com/Abiha2004/DAWH_Pharma"
    ws.cell(9, 2).font = FLINK
    ws.cell(10, 2).fill = INPUT
    for rr in range(4, 12):
        ws.merge_cells(start_row=rr, start_column=2, end_row=rr, end_column=6)
    r = section(ws, r, "Contents (click a sheet name)", 6)
    for name, desc in SHEETS:
        c = ws.cell(r, 1, name)
        c.hyperlink, c.font, c.border = f"#'{name}'!A1", FLINK, BOX
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        ws.cell(r, 2, desc).font = F
        for j in range(2, 7):
            ws.cell(r, j).border = BOX
        r += 1
    r = section(ws, r + 1, "Colour key", 6)
    for fill, txt in ((GREEN, "Sheet title"), (YELLOW, "Section / table name"), (PEACH, "Column headers"),
                      (INPUT, "Cell for the team to fill in"), (LGREEN, "Calculated with an Excel formula"),
                      (LBLUE, "Value read live from the data warehouse")):
        ws.cell(r, 1).fill = fill
        ws.cell(r, 2, txt).font = F
        r += 1
    widths(ws, [24, 30, 16, 26, 30, 20])


def build_problem(wb):
    ws = fresh_sheet(wb, "1.SDI.Problem", tab="1A3A5E")
    title(ws, "The SDI problem and how the BI dashboard solves it", 5)
    r = note(ws, 3, "Problem: a cold-chain pharma distributor sells through three channels (retail pharmacies, hospital "
                    "pharmacies, e-commerce) and also supplies 12 hospitals against monthly forecasts. Management could not "
                    "see in one place (a) which channel and which medicines make money, (b) whether the six regional "
                    "warehouses hold enough stock for what is being sold, (c) whether hospital forecasts match real "
                    "consumption and how much demand goes unmet, and (d) which medicines move fast or sit on shelves "
                    "(expiry risk for cold-chain products). Data arrived monthly in 7 files and was never consolidated.", 5)
    r = note(ws, r, "Solution: an automated SDI data mart (Airflow + Postgres star schema) feeding one BI dashboard that "
                    "answers the five questions below and refreshes itself every time new data lands.", 5, LBLUE)
    r = section(ws, r + 1, "Stakeholders and the decisions the dashboard supports", 5)
    r = table(ws, r, ["Stakeholder", "Decision", "Dashboard section", "KPI(s) used", "Action threshold"], [
        ["Commercial director", "Where to invest promotion budget; which channel to grow", "① Channels",
         "Net revenue, Gross margin %, Discount %", "Channel margin below 20% → review discounts"],
        ["Supply-chain / warehouse manager", "Re-balance stock between DCs; capacity planning", "② Warehouses",
         "Days of cover, Capacity used %, Stockout lot-days %, Near-expiry %", "Days of cover < 30 or stockout > 1%"],
        ["Hospital account manager", "Fix forecasts with hospitals; prioritise hospitals with unmet demand", "③ Hospitals",
         "Forecast accuracy, Forecast ÷ actual, Unfulfilled packs, Fill rate", "Accuracy < 85% or ratio outside 0.95-1.05"],
        ["Category / procurement manager", "Order more of fast movers, less of slow movers", "④ Movers",
         "Packs sold (top/bottom 10), disease area × channel", "Bottom-10 medicine with high stock → reduce orders"],
        ["Data / BI team", "Prove the mart is current and refreshed", "⑤ Refresh evidence + 'Data as of'",
         "Revenue/packs added per refresh", "New refresh bar missing → pipeline problem"],
    ], [26, 40, 20, 38, 34])
    r = section(ws, r, "Business questions → where they are answered", 5)
    table(ws, r, ["#", "Business question (from the project brief)", "Answered by panel(s)", "Chart type", "Gradient / colour"], [
        [1, "Channel revenue split & gross margin comparison (Retail vs Hospital vs E-commerce)",
         "Net revenue per month by channel; Revenue share by channel; Channel scorecard", "Stacked monthly bars, donut, table",
         "Channel colours fixed; margin heat light→navy"],
        [2, "Hospital forecast vs actual consumption ratio and unfulfilled demand analysis",
         "Forecast vs actual line; Forecast ÷ actual by disease area; Unfulfilled by disease area; Hospital scorecard",
         "Line, bar gauges, table", "Problems in orange ramp"],
        [3, "Top 10 fast-moving vs slow-moving cold-chain medicines by therapeutic class",
         "Top 10 fast movers; Bottom 10 slow movers; Disease area × channel", "Bar gauges, heat-map table",
         "Fast = navy ramp, slow = orange ramp"],
        [4, "Which warehouses carry the demand (professor: warehouse is important for any dashboard)",
         "Net revenue by warehouse; Warehouse performance matrix", "Bar gauge, heat-map table", "Volume navy, problems orange"],
        [5, "Is the data current / did the refresh work?", "Data as of; Revenue added by refresh; Refresh log", "Stat, columns, table", "Navy"],
    ], [5, 52, 52, 26, 30])


KPI_ROWS = [
    ["Net revenue (USD)", "Money earned after discounts", "SUM(net_sales)", "bi.v_sales", "Month × medicine × channel × warehouse",
     "Additive", "Navy, sparkline = monthly totals", "-"],
    ["Gross margin %", "Profitability of sales", "SUM(gross_margin) ÷ SUM(net_sales) × 100", "bi.v_sales", "Any", "Non-additive ratio",
     "Orange < 20%, amber 20-23%, navy ≥ 23%", "< 20% → review discounts"],
    ["Units sold (packs)", "Volume / velocity", "SUM(units)", "bi.v_sales", "Any", "Additive", "Mid blue, sparkline", "-"],
    ["Hospital forecast accuracy %", "How good hospital forecasts are", "(1 − Σ|forecast − consumed| ÷ Σ consumed) × 100 (WAPE)",
     "bi.v_hospital_demand", "Hospital × medicine × month", "Non-additive ratio", "Orange < 70, amber < 85, navy ≥ 85", "< 85% → re-forecast"],
    ["Unfulfilled hospital demand (packs)", "Patients' needs not met", "SUM(unfulfilled)", "bi.v_hospital_demand", "Any", "Additive",
     "Orange (problem)", "Any increase month-on-month"],
    ["Hospital fill rate %", "Share of requested packs received", "SUM(received) ÷ SUM(requested) × 100", "bi.v_hospital_demand", "Any",
     "Non-additive ratio", "Orange < 90, amber < 95, navy ≥ 95", "< 95%"],
    ["Revenue share by channel %", "Channel mix", "channel revenue ÷ total revenue", "bi.v_sales", "Channel", "Ratio", "Channel colours", "-"],
    ["Avg basket (USD)", "Spend per transaction", "SUM(net_sales) ÷ SUM(txn_count)", "bi.v_sales", "Channel", "Ratio", "-", "-"],
    ["Discount %", "Price give-away", "SUM(discount) ÷ SUM(gross_sales) × 100", "bi.v_sales", "Channel", "Ratio", "-", "> 5%"],
    ["Avg stock (packs)", "Average packs on hand per day", "Σ monthly(Σ available_qty ÷ days in month) ÷ months", "bi.v_warehouse_stock",
     "Warehouse", "Semi-additive (average over time)", "Heat light→navy", "-"],
    ["Days of cover", "How long stock lasts at current outflow", "Avg stock ÷ (Σ shipped ÷ (months × 30.4))", "bi.v_warehouse_stock",
     "Warehouse", "Ratio", "Heat light→navy", "< 30 days → replenish"],
    ["Capacity used %", "Space utilisation", "Avg stock ÷ total_capacity_packs × 100", "bi.v_warehouse_stock", "Warehouse", "Ratio",
     "In-cell bar", "> 85% → overstock"],
    ["Stockout lot-days %", "How often lots were out of stock", "Σ stockout_flag ÷ snapshot rows × 100", "bi.v_warehouse_stock",
     "Warehouse", "Ratio", "Orange heat", "> 1%"],
    ["Near-expiry %", "Expiry risk", "Σ near_expiry_flag ÷ snapshot rows × 100", "bi.v_warehouse_stock", "Warehouse", "Ratio",
     "Orange heat", "> 10%"],
    ["Forecast ÷ actual ratio", "Bias of hospital forecasts", "SUM(forecast) ÷ SUM(consumed)", "bi.v_hospital_demand",
     "Disease area / hospital", "Ratio", "Navy inside 0.95-1.05, orange outside", "outside 0.95-1.05"],
    ["Unfulfilled %", "Unmet share of requests", "SUM(unfulfilled) ÷ SUM(requested) × 100", "bi.v_hospital_demand", "Hospital", "Ratio",
     "Orange heat", "> 1%"],
    ["Revenue added by refresh", "Proof of refresh", "SUM(net_sales_usd) per load batch's refresh_id", "bi.v_refresh_contribution",
     "Refresh", "Additive", "Navy columns", "missing bar"],
]


def build_kpis(wb):
    ws = fresh_sheet(wb, "2.KPI.Dictionary", tab="1A3A5E")
    title(ws, "KPI dictionary - every number on the BI dashboard", 8)
    table(ws, 3, ["KPI", "Business meaning", "Formula", "Source view", "Grain", "Additivity", "Colour rule", "Action threshold"],
          KPI_ROWS, [28, 30, 44, 22, 26, 22, 34, 24])


def _panel_type(p):
    t = p["type"]
    if t == "timeseries":
        draw = p["fieldConfig"]["defaults"].get("custom", {}).get("drawStyle")
        return "Stacked monthly bars" if draw == "bars" else "Line (monthly)"
    return {"stat": "KPI card", "bargauge": "Horizontal gradient bars", "table": "Table / heat map", "piechart": "Donut",
            "barchart": "Column chart", "text": "Header"}.get(t, t)


WHY = {
    "KPI card": "One number answers 'how are we doing' at a glance; top row = first thing the eye reads (Z-pattern)",
    "Stacked monthly bars": "Shows the total AND the channel mix per real month; seasonality visible",
    "Line (monthly)": "Two series over time; the gap between forecast and actual is the error",
    "Horizontal gradient bars": "Ranked comparison with long labels; light→dark gradient = low→high intensity",
    "Table / heat map": "Many measures per entity; coloured cells highlight highs (navy) and problems (orange)",
    "Donut": "Part-to-whole with only 3 slices (channels)",
    "Column chart": "Compare a few discrete refreshes side by side",
}


def build_design(wb):
    ws = fresh_sheet(wb, "3.Dashboard.Design", tab="1A3A5E")
    title(ws, "Dashboard design - BI · Sales & Demand Intelligence (Grafana uid bi-sdi)", 9)
    r = note(ws, 3, "Layout principle: Z/F reading pattern - header and 'data as of' (top), six KPI cards left→right, then five "
                    "question bands from most to least strategic. Warehouses get their own band (professor's tip). Gradients mean "
                    "intensity only: light blue → navy for volume/money, light → deep orange for problems. Grid = 24 columns.", 9, LBLUE)
    current = ""
    data = []
    for p in DASH["panels"]:
        if p["type"] == "row":
            current = p["title"].split("·")[0].strip()
            continue
        g = p["gridPos"]
        kind = "Header" if p["type"] == "text" else _panel_type(p)
        data.append([current or "Top", p.get("title") or "Header & business questions", kind, WHY.get(kind, "Title and questions"),
                     g["x"], g["y"], g["w"], g["h"], (p.get("description") or "")[:200]])
    table(ws, r + 1, ["Section", "Panel", "Chart type", "Why this chart", "x", "y", "w", "h", "Description / tooltip"],
          data, [30, 40, 22, 52, 5, 5, 5, 5, 60])


def build_semantic(wb):
    ws = fresh_sheet(wb, "4.Semantic.Layer", tab="5F93BE")
    title(ws, "BI semantic layer - views in schema bi (sql/bi/50_bi_semantic_layer.sql)", 6)
    r = note(ws, 3, "Lineage: CSV → raw (bronze) → staging (silver) → dwh star schema (gold) → mart.mv_* (pre-aggregated, refreshed "
                    "CONCURRENTLY by Airflow sdi_05) → bi.v_* (business names) → Grafana. The BI tool never reads raw tables.", 6, LBLUE)
    lineage = {"v_sales": "mart.mv_sales_month_med_channel ⟵ dwh.fact_pharmacy_sales + dim_date/medicine/channel/warehouse",
               "v_hospital_demand": "mart.mv_demand_month_hospital ⟵ dwh.fact_hospital_demand + dim_organization/medicine",
               "v_warehouse_stock": "mart.mv_inventory_month_wh_med ⟵ dwh.fact_inventory_snapshot + dim_warehouse/medicine",
               "v_refresh_contribution": "mart.mv_refresh_contribution ⟵ dwh.fact_pharmacy_sales ⋈ ops.batch_load_log + ops.refresh_log"}
    cols = q("""SELECT table_name, column_name, data_type, ordinal_position FROM information_schema.columns
                WHERE table_schema = 'bi' ORDER BY table_name, ordinal_position""")
    counts = {t: int(q(f"SELECT count(*) AS n FROM bi.{t}").iat[0, 0]) for t in lineage}
    r = table(ws, r + 1, ["View", "Built from (lineage)", "Rows now", "Grain"], [
        ["bi.v_sales", lineage["v_sales"], counts["v_sales"], "Month × medicine × channel × warehouse"],
        ["bi.v_hospital_demand", lineage["v_hospital_demand"], counts["v_hospital_demand"], "Month × hospital × medicine × disease"],
        ["bi.v_warehouse_stock", lineage["v_warehouse_stock"], counts["v_warehouse_stock"], "Month × warehouse × medicine"],
        ["bi.v_refresh_contribution", lineage["v_refresh_contribution"], counts["v_refresh_contribution"], "Refresh"],
    ], [28, 70, 12, 40])
    for rr in range(r - len(lineage) - 1, r - 1):
        ws.cell(rr, 3).fill = LBLUE
    r = section(ws, r, "Columns", 6)
    table(ws, r, ["View", "Column", "Data type", "#"], rows(cols))


def build_filters(wb):
    ws = fresh_sheet(wb, "5.Filters", tab="5F93BE")
    title(ws, "Filters & interactions (all tested in Grafana)", 4)
    table(ws, 3, ["Control", "Values", "Drives", "How it works"], [
        ["Time range (top right)", "Default 2023-01-01 → now", "Every panel except the refresh band",
         "$__timeFilter(month) on the month column of each view"],
        ["Channel", "Retail Pharmacy, Hospital Pharmacy, E-commerce (multi-select, All)", "Sales KPIs, ①, ②, ④",
         "channel_name IN ($channel)"],
        ["Disease area", "7 disease categories (multi-select, All)", "All sales, hospital and stock panels", "disease_category IN ($category)"],
        ["Region", "Midwest, Northeast, South, West (multi-select, All)", "Warehouse region for sales/stock, hospital region for demand",
         "*_region IN ($region)"],
        ["Reset filters link", "-", "Whole dashboard", "Reloads /d/bi-sdi with no variables and the default time range"],
        ["Hover tooltips (shared crosshair)", "-", "All charts", "graphTooltip = 1 → one month highlighted on every chart"],
        ["Auto-refresh 30 s", "-", "Whole dashboard", "New refresh appears without reloading the page"],
        ["Table column filters / sort", "-", "All tables", "filterable = true; click a header to sort"],
    ], [28, 52, 44, 56])


def build_sql(wb):
    ws = fresh_sheet(wb, "6.Panel.SQL", tab="5F93BE")
    title(ws, "Panel SQL + measured execution time (macros replaced with 'All' / full time range)", 4)
    vals = {}
    for v in DASH["templating"]["list"]:
        vs = q(v["query"]).iloc[:, 0].tolist()
        vals[v["name"]] = ",".join("'" + str(x).replace("'", "''") + "'" for x in vs)
    data = []
    for p in DASH["panels"]:
        for t in p.get("targets", []):
            s = re.sub(r"\$__timeFilter\((\w+)\)", r"\1 BETWEEN '2023-01-01' AND now()", t["rawSql"])
            for k, v in vals.items():
                s = s.replace("$" + k, v)
            t0 = time.perf_counter()
            df = q(s)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            data.append([p["title"], t["rawSql"], len(df), ms])
    r = table(ws, 3, ["Panel", "SQL (as stored in the dashboard)", "Rows", "Client time ms"], data, [34, 110, 8, 14])
    for rr in range(4, 4 + len(data)):
        ws.row_dimensions[rr].height = 90
        ws.cell(rr, 2).font = Font(name="Consolas", size=8)
        ws.cell(rr, 4).fill = LBLUE
    c = ws.cell(r, 3, "Average")
    c.font = FB
    formula_col(ws, 4, r, r, "0.0", lambda _: f"=AVERAGE(D4:D{3 + len(data)})")


def build_channel(wb):
    ws = fresh_sheet(wb, "7.Channel.Analysis", tab="FF9300")
    title(ws, "① Channel revenue split & gross margin", 10)
    df = q("""SELECT channel_name, sum(txn_count) AS txns, sum(units) AS units, round(sum(gross_sales),2) AS gross,
                     round(sum(discount),2) AS discount, round(sum(net_sales),2) AS net, round(sum(gross_margin),2) AS margin
              FROM bi.v_sales GROUP BY 1 ORDER BY net DESC""")
    hdr = ["Channel", "Transactions", "Packs", "Gross sales $", "Discount $", "Net revenue $", "Gross margin $",
           "Revenue share %", "Margin %", "Discount %", "Avg basket $"]
    r0 = 4
    table(ws, r0 - 1, hdr, rows(df), [20, 14, 12, 16, 14, 16, 16, 14, 12, 12, 13], {2: "#,##0", 3: "#,##0", 4: "#,##0", 5: "#,##0", 6: "#,##0", 7: "#,##0"})
    r1 = r0 + len(df) - 1
    tot = r1 + 1
    ws.cell(tot, 1, "Total").font = FB
    for col in range(2, 8):
        L = get_column_letter(col)
        formula_col(ws, col, tot, tot, "#,##0", lambda _, L=L: f"=SUM({L}{r0}:{L}{r1})")
    formula_col(ws, 8, r0, tot, "0.0", lambda r: f"=F{r}/F${tot}*100")
    formula_col(ws, 9, r0, tot, "0.0", lambda r: f"=G{r}/F{r}*100")
    formula_col(ws, 10, r0, tot, "0.0", lambda r: f"=E{r}/D{r}*100")
    formula_col(ws, 11, r0, tot, "0.00", lambda r: f"=F{r}/B{r}")
    ch = BarChart()
    ch.add_data(Reference(ws, min_col=6, min_row=r0 - 1, max_row=r1), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=r0, max_row=r1))
    ws.add_chart(style_chart(ch, "Net revenue by channel", "USD"), "M3")

    m = q("""SELECT to_char(month, 'YYYY-MM') AS month,
                    round(sum(net_sales) FILTER (WHERE channel_name = 'Retail Pharmacy')) AS retail,
                    round(sum(net_sales) FILTER (WHERE channel_name = 'Hospital Pharmacy')) AS hospital,
                    round(sum(net_sales) FILTER (WHERE channel_name = 'E-commerce')) AS ecom
             FROM bi.v_sales GROUP BY month ORDER BY month""")
    s = tot + 3
    s = section(ws, s, "Monthly net revenue by channel (feeds the stacked bar chart)", 6)
    table(ws, s, ["Month", "Retail Pharmacy $", "Hospital Pharmacy $", "E-commerce $", "Total $", "E-com share %"], rows(m),
          number_formats={2: "#,##0", 3: "#,##0", 4: "#,##0"})
    a, b = s + 1, s + len(m)
    formula_col(ws, 5, a, b, "#,##0", lambda r: f"=SUM(B{r}:D{r})")
    formula_col(ws, 6, a, b, "0.0", lambda r: f"=D{r}/E{r}*100")
    ch2 = BarChart()
    ch2.type, ch2.grouping, ch2.overlap = "col", "stacked", 100
    ch2.add_data(Reference(ws, min_col=2, max_col=4, min_row=s, max_row=b), titles_from_data=True)
    ch2.set_categories(Reference(ws, min_col=1, min_row=a, max_row=b))
    ch2 = style_chart(ch2, "Net revenue per month by channel (stacked)", "USD")
    ch2.width, ch2.height = 26, 9
    ws.add_chart(ch2, "M20")


def build_warehouse(wb):
    ws = fresh_sheet(wb, "8.Warehouse.Analysis", tab="FF9300")
    title(ws, "② Warehouses - revenue served, stock cover and stock health", 11)
    df = q("""
WITH s AS (SELECT warehouse_name, sum(net_sales) AS rev, sum(units) AS units FROM bi.v_sales GROUP BY 1),
     k AS (SELECT warehouse_name, max(warehouse_region) AS region, max(total_capacity_packs) AS cap,
                  count(DISTINCT month) AS months, sum(avg_daily_stock) AS sum_monthly_avg_stock, sum(shipped_qty) AS shipped,
                  sum(snapshot_rows) AS snap, sum(stockout_lot_days) AS so, sum(near_expiry_lot_days) AS ne
           FROM bi.v_warehouse_stock GROUP BY 1)
SELECT k.warehouse_name, k.region, round(s.rev) AS rev, s.units, k.cap, k.months, round(k.sum_monthly_avg_stock) AS sum_stock,
       k.shipped, k.snap, k.so, k.ne
FROM k LEFT JOIN s USING (warehouse_name) ORDER BY rev DESC""")
    hdr = ["Warehouse", "Region", "Net revenue served $", "Packs sold", "Capacity (packs)", "Months", "Σ monthly avg stock",
           "Packs shipped", "Snapshot lot-days", "Stockout lot-days", "Near-expiry lot-days",
           "Avg stock (packs)", "Days of cover", "Capacity used %", "Stockout %", "Near-expiry %", "Revenue share %"]
    r0 = 4
    table(ws, 3, hdr, rows(df), [30, 11, 16, 12, 13, 8, 15, 13, 13, 13, 14, 13, 12, 13, 11, 12, 13],
          {3: "#,##0", 4: "#,##0", 5: "#,##0", 7: "#,##0", 8: "#,##0", 9: "#,##0"})
    r1 = r0 + len(df) - 1
    formula_col(ws, 12, r0, r1, "#,##0", lambda r: f"=G{r}/F{r}")
    formula_col(ws, 13, r0, r1, "0", lambda r: f"=L{r}/(H{r}/(F{r}*30.4))")
    formula_col(ws, 14, r0, r1, "0.0", lambda r: f"=L{r}/E{r}*100")
    formula_col(ws, 15, r0, r1, "0.00", lambda r: f"=J{r}/I{r}*100")
    formula_col(ws, 16, r0, r1, "0.0", lambda r: f"=K{r}/I{r}*100")
    formula_col(ws, 17, r0, r1, "0.0", lambda r: f"=C{r}/SUM(C${r0}:C${r1})*100")
    note(ws, r1 + 2, "Days of cover = average stock ÷ average packs shipped per day. Stockout % and near-expiry % are shares of "
                     "lot-day snapshots. All green cells are live Excel formulas over the blue warehouse values.", 11, LBLUE)
    ch = BarChart()
    ch.type = "bar"
    ch.add_data(Reference(ws, min_col=3, min_row=3, max_row=r1), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=r0, max_row=r1))
    ws.add_chart(style_chart(ch, "Net revenue fulfilled by warehouse", "USD"), f"A{r1 + 5}")
    ch2 = BarChart()
    ch2.add_data(Reference(ws, min_col=13, min_row=3, max_row=r1), titles_from_data=True)
    ch2.set_categories(Reference(ws, min_col=1, min_row=r0, max_row=r1))
    ws.add_chart(style_chart(ch2, "Days of cover by warehouse", "days", colors=(MID_HEX,)), f"H{r1 + 5}")


def build_hospital(wb):
    ws = fresh_sheet(wb, "9.Hospital.Analysis", tab="FF9300")
    title(ws, "③ Hospital forecast vs actual consumption & unfulfilled demand", 11)
    df = q("""SELECT hospital, max(hospital_type) AS type, max(hospital_region) AS region, sum(forecast) AS forecast,
                     sum(consumed) AS consumed, sum(abs_forecast_error) AS abs_err, sum(requested) AS requested,
                     sum(received) AS received, sum(unfulfilled) AS unfulfilled, sum(stockout_days) AS stockout_days
              FROM bi.v_hospital_demand GROUP BY 1 ORDER BY unfulfilled DESC""")
    hdr = ["Hospital", "Type", "Region", "Forecast", "Consumed", "Σ|forecast − consumed|", "Requested", "Received",
           "Unfulfilled", "Stockout days", "Forecast ÷ actual", "Forecast accuracy %", "Fill rate %", "Unfulfilled %"]
    r0 = 4
    table(ws, 3, hdr, rows(df), [32, 24, 11, 12, 12, 14, 12, 12, 12, 12, 13, 14, 11, 12], {k: "#,##0" for k in range(4, 11)})
    r1 = r0 + len(df) - 1
    tot = r1 + 1
    ws.cell(tot, 1, "All hospitals").font = FB
    for col in range(4, 11):
        L = get_column_letter(col)
        formula_col(ws, col, tot, tot, "#,##0", lambda _, L=L: f"=SUM({L}{r0}:{L}{r1})")
    formula_col(ws, 11, r0, tot, "0.000", lambda r: f"=D{r}/E{r}")
    formula_col(ws, 12, r0, tot, "0.0", lambda r: f"=(1-F{r}/E{r})*100")
    formula_col(ws, 13, r0, tot, "0.0", lambda r: f"=H{r}/G{r}*100")
    formula_col(ws, 14, r0, tot, "0.00", lambda r: f"=I{r}/G{r}*100")

    m = q("""SELECT to_char(month, 'YYYY-MM') AS month, sum(forecast) AS forecast, sum(consumed) AS consumed,
                    sum(unfulfilled) AS unfulfilled FROM bi.v_hospital_demand GROUP BY month ORDER BY month""")
    s = section(ws, tot + 3, "Monthly forecast vs actual consumption (feeds the line chart)", 6)
    table(ws, s, ["Month", "Forecast", "Consumed", "Unfulfilled", "Forecast ÷ actual"], rows(m), number_formats={2: "#,##0", 3: "#,##0", 4: "#,##0"})
    a, b = s + 1, s + len(m)
    formula_col(ws, 5, a, b, "0.000", lambda r: f"=B{r}/C{r}")
    ch = LineChart()
    ch.add_data(Reference(ws, min_col=2, max_col=3, min_row=s, max_row=b), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=a, max_row=b))
    ch = style_chart(ch, "Hospital forecast vs actual consumption (packs / month)", "packs")
    ch.series[0].graphicalProperties.line.dashStyle = "dash"
    ch.width, ch.height = 24, 9
    ws.add_chart(ch, f"G{s}")

    d = q("""SELECT disease_category, sum(forecast) AS forecast, sum(consumed) AS consumed, sum(unfulfilled) AS unfulfilled
             FROM bi.v_hospital_demand GROUP BY 1 ORDER BY unfulfilled DESC""")
    s2 = section(ws, b + 3, "By disease area", 6)
    table(ws, s2, ["Disease area", "Forecast", "Consumed", "Unfulfilled", "Forecast ÷ actual"], rows(d), number_formats={2: "#,##0", 3: "#,##0", 4: "#,##0"})
    formula_col(ws, 5, s2 + 1, s2 + len(d), "0.000", lambda r: f"=B{r}/C{r}")


def build_movers(wb):
    ws = fresh_sheet(wb, "10.Fast.Slow.Movers", tab="FF9300")
    title(ws, "④ Top 10 fast-moving vs bottom 10 slow-moving medicines by therapeutic class", 8)
    base = """SELECT brand_name, generic_name, therapeutic_class, disease_category, storage_type, sum(units) AS packs,
                     round(sum(net_sales)) AS revenue FROM bi.v_sales GROUP BY 1,2,3,4,5"""
    total = float(q("SELECT sum(units) FROM bi.v_sales").iat[0, 0])
    fast = q(base + " ORDER BY packs DESC LIMIT 10")
    slow = q(base + " HAVING sum(units) > 0 ORDER BY packs ASC LIMIT 10")
    ws.cell(3, 1, "Total packs sold (all medicines)").font = FB
    c = ws.cell(3, 6, total)
    c.fill, c.number_format = LBLUE, "#,##0"
    hdr = ["Brand", "Generic", "Therapeutic class", "Disease area", "Storage", "Packs", "Net revenue $", "Share of packs %"]
    s = section(ws, 5, "Top 10 fast movers", 8)
    table(ws, s, hdr, rows(fast), [20, 24, 30, 32, 12, 11, 14, 14], {6: "#,##0", 7: "#,##0"})
    formula_col(ws, 8, s + 1, s + 10, "0.00", lambda r: f"=F{r}/$F$3*100")
    ch = BarChart()
    ch.type = "bar"
    ch.add_data(Reference(ws, min_col=6, min_row=s, max_row=s + 10), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=s + 1, max_row=s + 10))
    ws.add_chart(style_chart(ch, "Top 10 fast movers (packs)"), "J5")
    s2 = section(ws, s + 13, "Bottom 10 slow movers", 8)
    table(ws, s2, hdr, rows(slow), number_formats={6: "#,##0", 7: "#,##0"})
    formula_col(ws, 8, s2 + 1, s2 + 10, "0.00", lambda r: f"=F{r}/$F$3*100")
    ch2 = BarChart()
    ch2.type = "bar"
    ch2.add_data(Reference(ws, min_col=6, min_row=s2, max_row=s2 + 10), titles_from_data=True)
    ch2.set_categories(Reference(ws, min_col=1, min_row=s2 + 1, max_row=s2 + 10))
    ws.add_chart(style_chart(ch2, "Bottom 10 slow movers (packs)", colors=(ORANGE_HEX,)), f"J{s2 - 1}")
    x = q("""SELECT disease_category, sum(units) FILTER (WHERE channel_name = 'Retail Pharmacy') AS retail,
                    sum(units) FILTER (WHERE channel_name = 'Hospital Pharmacy') AS hospital,
                    sum(units) FILTER (WHERE channel_name = 'E-commerce') AS ecom
             FROM bi.v_sales GROUP BY 1 ORDER BY 2 DESC""")
    s3 = section(ws, s2 + 13, "Packs sold: disease area × channel", 8)
    table(ws, s3, ["Disease area", "Retail", "Hospital", "E-commerce", "Total", "E-com share %"], rows(x), number_formats={2: "#,##0", 3: "#,##0", 4: "#,##0"})
    formula_col(ws, 5, s3 + 1, s3 + len(x), "#,##0", lambda r: f"=SUM(B{r}:D{r})")
    formula_col(ws, 6, s3 + 1, s3 + len(x), "0.0", lambda r: f"=D{r}/E{r}*100")


def build_refresh(wb):
    ws = fresh_sheet(wb, "11.Refresh.Evidence", tab="C00000")
    title(ws, "Refresh evidence - the BI dashboard before and after each refresh", 8)
    r = note(ws, 3, "Each column is a snapshot of the dashboard's headline KPIs captured right after a refresh finished "
                    "(R2 = state before the BI demo; R3 and R4 = the two live refreshes shown in the video). Green rows are "
                    "Excel formulas: how much each refresh changed the picture.", 8, LBLUE)
    snaps = json.loads(EVIDENCE.read_text()) if EVIDENCE.exists() else []
    labels = [("data_as_of", "Data as of", None), ("months", "Months of sales data", "0"), ("txns", "Sales transactions", "#,##0"),
              ("net_revenue", "Net revenue $", "#,##0"), ("units", "Packs sold", "#,##0"), ("margin_pct", "Gross margin %", "0.00"),
              ("forecast_acc", "Hospital forecast accuracy %", "0.00"), ("unfulfilled", "Unfulfilled hospital packs", "#,##0"),
              ("fill_rate", "Hospital fill rate %", "0.00")]
    hdr = ["KPI"] + [s["label"].replace("after_", "After ") for s in snaps]
    data = []
    for key, name, _ in labels:
        row = [name]
        for s in snaps:
            v = s.get(key)
            try:
                v = float(v) if key != "data_as_of" else v
            except (TypeError, ValueError):
                pass
            row.append(v)
        data.append(row)
    r0 = r + 1
    table(ws, r0, hdr, data, [34] + [18] * max(1, len(snaps)) + [20, 20])
    for i, (_, _, fmt) in enumerate(labels, 1):
        for j in range(2, 2 + len(snaps)):
            c = ws.cell(r0 + i, j)
            c.fill = LBLUE
            if fmt:
                c.number_format = fmt
    if len(snaps) >= 2:
        dcol = 2 + len(snaps)
        for k in range(1, len(snaps)):
            col = dcol + k - 1
            hc = ws.cell(r0, col, f"Δ {snaps[k]['label'].replace('after_', '')} vs {snaps[k - 1]['label'].replace('after_', '')}")
            hc.font, hc.fill, hc.border, hc.alignment = FB, PEACH, BOX, CENTER
            prev, cur = get_column_letter(1 + k), get_column_letter(2 + k)
            for i, (key, _, fmt) in enumerate(labels, 1):
                rr = r0 + i
                if key == "data_as_of":
                    formula_col(ws, col, rr, rr, "@", lambda _r, p=prev, c=cur: f'={p}{_r}&" → "&{c}{_r}')
                else:
                    formula_col(ws, col, rr, rr, fmt or "0", lambda _r, p=prev, c=cur: f"={c}{_r}-{p}{_r}")
            ws.column_dimensions[get_column_letter(col)].width = 20
    rc = q("""SELECT refresh_id, data_period, sales_txns, units, round(net_sales) AS net_sales, round(gross_margin) AS gm,
                     to_char(finished_at, 'YYYY-MM-DD HH24:MI') AS completed FROM bi.v_refresh_contribution ORDER BY refresh_id""")
    s = section(ws, r0 + len(labels) + 3, "What each refresh added to the data mart (bi.v_refresh_contribution)", 8)
    table(ws, s, ["Refresh", "Data period", "Sales transactions", "Packs", "Net revenue $", "Gross margin $", "Completed", "Margin %"],
          rows(rc), number_formats={3: "#,##0", 4: "#,##0", 5: "#,##0", 6: "#,##0"})
    formula_col(ws, 8, s + 1, s + len(rc), "0.0", lambda r_: f"=F{r_}/E{r_}*100")
    ch = BarChart()
    first = s + 2  # skip R0 (history) so monthly refreshes are readable
    ch.add_data(Reference(ws, min_col=5, min_row=s, max_row=s + len(rc)), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=s + 1, max_row=s + len(rc)))
    ws.add_chart(style_chart(ch, "Net revenue loaded by each refresh"), f"J{s}")
    _ = first


def build_insights(wb):
    ws = fresh_sheet(wb, "12.Insights.Actions", tab="1A3A5E")
    title(ws, "Insights the dashboard surfaces and the action each one triggers", 5)
    ch = q("""SELECT channel_name, sum(net_sales) AS net, 100 * sum(gross_margin) / sum(net_sales) AS m FROM bi.v_sales
              GROUP BY 1 ORDER BY net DESC""")
    tot = ch["net"].sum()
    top = ch.iloc[0]
    jan = q("""SELECT avg(v) FILTER (WHERE extract(month FROM month) = 1) / avg(v) FILTER (WHERE extract(month FROM month) <> 1) AS ratio
               FROM (SELECT month, sum(net_sales) AS v FROM bi.v_sales WHERE month >= '2024-01-01' GROUP BY 1) t""").iat[0, 0]
    wh = q("""SELECT s.warehouse_name, s.v, 100 * k.stock / k.cap AS used FROM
              (SELECT warehouse_name, sum(net_sales) AS v FROM bi.v_sales WHERE warehouse_name <> 'Unknown' GROUP BY 1) s
              JOIN (SELECT warehouse_name, sum(avg_daily_stock) / count(DISTINCT month) AS stock, max(total_capacity_packs) AS cap
                    FROM bi.v_warehouse_stock GROUP BY 1) k USING (warehouse_name) ORDER BY 2 DESC""")
    hosp = q("""SELECT hospital, sum(unfulfilled) AS u FROM bi.v_hospital_demand GROUP BY 1 ORDER BY 2 DESC LIMIT 1""")
    acc = q("SELECT 100 * (1 - sum(abs_forecast_error)::numeric / sum(consumed)) AS a, 100.0 * sum(received) / sum(requested) AS f FROM bi.v_hospital_demand")
    fast = q("SELECT brand_name, therapeutic_class, sum(units) AS u FROM bi.v_sales GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 1")
    slow = q("SELECT brand_name, therapeutic_class, sum(units) AS u FROM bi.v_sales GROUP BY 1, 2 HAVING sum(units) > 0 ORDER BY 3 LIMIT 1")
    data = [
        ["① Channels", f"{top['channel_name']} earns {100 * top['net'] / tot:.0f}% of net revenue; gross margin is almost identical in every channel "
                      f"(≈{ch['m'].mean():.1f}%), so revenue differences come from volume, not price.",
         "Grow volume rather than price: channel margins do not differ enough to justify shifting mix.", "Commercial director"],
        ["① Seasonality", f"January revenue is about {float(jan):.1f}× an average month (winter respiratory/infectious peak).",
         "Build cold-chain stock in Dec; plan promotions outside January.", "Commercial + supply chain"],
        ["② Warehouses", f"{wh.iloc[0]['warehouse_name']} serves the most revenue ({100 * wh.iloc[0]['v'] / wh['v'].sum():.0f}%) while "
                        f"using {float(wh.iloc[0]['used']):.0f}% of its capacity; {wh.iloc[-1]['warehouse_name']} serves the least.",
         "Keep the busiest hub's cold-chain stock topped up (watch days of cover); move slow stock out of low-revenue DCs.",
         "Warehouse manager"],
        ["③ Hospitals", f"Forecast accuracy {float(acc.iat[0, 0]):.1f}% and fill rate {float(acc.iat[0, 1]):.1f}%: forecasts are good but "
                       f"~{100 - float(acc.iat[0, 1]):.0f}% of requested packs are not received.",
         f"Start with {hosp.iat[0, 0]} (highest unfulfilled packs) - review approval rules and lead times.", "Hospital account manager"],
        ["④ Movers", f"Fastest: {fast.iat[0, 0]} ({fast.iat[0, 1]}). Slowest: {slow.iat[0, 0]} ({slow.iat[0, 1]}).",
         "Keep fast movers on safety stock; cut order sizes for slow movers to avoid cold-chain expiry.", "Procurement"],
        ["⑤ Refresh", "Each refresh adds a new month to every trend and a new bar to the refresh band within minutes, with no manual step.",
         "Management can trust the 'Data as of' card - decisions are made on current data.", "All"],
    ]
    table(ws, 3, ["Area", "What the dashboard shows (live numbers)", "Decision / action", "Owner"], data, [16, 80, 70, 24])
    for rr in range(4, 4 + len(data)):
        ws.row_dimensions[rr].height = 42


def build_assumptions(wb):
    ws = fresh_sheet(wb, "13.Assumptions", tab="8FA3B8")
    title(ws, "Assumptions and business rules (BI layer)", 3)
    table(ws, 3, ["#", "Assumption / rule", "Why"], [
        [1, "Revenue = net_sales_usd (after discount, before tax).", "Matches finance's definition of earned revenue."],
        [2, "Gross margin = net sales − COGS as delivered in the source; margin % is always recomputed from sums, never averaged.",
         "Ratios are non-additive - averaging percentages would be wrong."],
        [3, "Channels in sales: Retail Pharmacy, Hospital Pharmacy, E-commerce. 'Hospital System Demand' is demand, not a sale.",
         "Keeps revenue and demand in separate facts (drill-across on month × medicine)."],
        [4, "Hospital forecast accuracy uses WAPE at hospital × medicine × month grain.", "Large and small medicines weighted by volume."],
        [5, "Days of cover uses packs shipped (all outbound) as daily outflow and 30.4 days per month.",
         "Warehouses also supply hospitals, not only the sales in fact_pharmacy_sales."],
        [6, "Fast/slow movers ranked by packs sold in the selected period and filters.", "Velocity is what drives replenishment."],
        [7, "Dimension attributes come from the SCD2 version valid at the time of the sale (history-correct reporting).",
         "A price change in R2 does not rewrite earlier months."],
        [8, "Time filter works on month; the dashboard default is 2023-01-01 → now so new refresh months appear automatically.",
         "No hard-coded dates in panels."],
        [9, "Sales with an unknown warehouse are kept in totals but excluded from warehouse rankings and region filtering.",
         "Unknown member (-1) is a data-quality artefact, not a real DC."],
        [10, "R3 (Mar 2026) and R4 (Apr 2026) are the two refreshes demonstrated for Phase 1-BI; Phases 2-3 continue with R5-R8.",
         "Two live refreshes are required in the demo."],
    ], [5, 90, 60])


def build_demo(wb):
    ws = fresh_sheet(wb, "14.Demo.Refresh.Plan", tab="8FA3B8")
    title(ws, "Demo plan - refreshing the data mart and BI dashboard twice", 4)
    table(ws, 3, ["Step", "Action", "What changes on the BI dashboard", "Where to look"], [
        [1, "Open the BI dashboard: Data as of = Feb 2026 · R2", "Baseline", "Top-right card, KPI row"],
        [2, "Airflow → sdi_00_data_generator → Trigger with refresh_id = R3", "Nothing yet (files generated, pipeline running)", "Airflow grid"],
        [3, "Wait until sdi_05 turns green (~10 min)", "Data as of → Mar 2026 · R3; KPIs increase; new month on every trend; new bar R3",
         "Card, KPI sparklines, stacked bars, forecast line, refresh band"],
        [4, "Trigger sdi_00 again with refresh_id = R4", "-", "Airflow"],
        [5, "Wait until sdi_05 is green", "Data as of → Apr 2026 · R4; second new bar; refresh log shows R3 and R4", "Same panels"],
        [6, "Compare numbers with sheet 11.Refresh.Evidence", "Totals match the deltas captured here", "This workbook"],
    ], [6, 60, 70, 40])


def main(out: str) -> None:
    wb = Workbook()
    build_cover(wb)
    for fn in (build_problem, build_kpis, build_design, build_semantic, build_filters, build_sql, build_channel,
               build_warehouse, build_hospital, build_movers, build_refresh, build_insights, build_assumptions, build_demo):
        fn(wb)
        print("built", fn.__name__)
    for ws in wb.worksheets:
        ws.sheet_view.zoomScale = 90
        for row in ws.iter_rows():
            for c in row:
                if c.alignment is None or not c.alignment.wrap_text:
                    c.alignment = Alignment(wrap_text=True, vertical="top", horizontal=c.alignment.horizontal if c.alignment else None)
    wb.save(out)
    print("saved", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "docs" / "SDI.Excel.BI.xlsx"))
