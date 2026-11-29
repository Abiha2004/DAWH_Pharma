// Builds docs/Phase.1.BI.Report.docx (then converted to PDF). Run from repo root: node docs/report_src/build_bi_report.js
// Run from repo root:  node docs/report_src/build_reports.js
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, LevelFormat, BorderStyle, Footer, PageNumber, TabStopType,
} = require("docx");

const IMG = path.join(__dirname, "..", "img");
const W = 9638;                     // A4 content width in DXA with 2 cm margins
const FONT = "Arial";
const BODY = 22;                    // 11 pt
const SMALL = 18;                   // 9 pt for tables and captions

const p = (text, opts = {}) => new Paragraph({
  spacing: { after: opts.after ?? 100, before: opts.before ?? 0, line: 252 },
  alignment: opts.align,
  keepNext: opts.keepNext,
  children: (Array.isArray(text) ? text : [text]).map(t => typeof t === "string" ? new TextRun({ text: t, size: opts.size || BODY, font: FONT }) : t),
});
const b = (t, size = BODY) => new TextRun({ text: t, bold: true, size, font: FONT });
const r = (t, size = BODY) => new TextRun({ text: t, size, font: FONT });
const h1 = t => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const h2 = t => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const bullet = (parts, lvl = 0) => new Paragraph({
  numbering: { reference: "bul", level: lvl }, spacing: { after: 40, line: 252 },
  children: (Array.isArray(parts) ? parts : [parts]).map(t => typeof t === "string" ? r(t) : t),
});
const img = (file, widthPx, caption) => {
  const meta = require("child_process").execSync(`python3 -c "from PIL import Image; print(*Image.open('${path.join(IMG, file)}').size)"`).toString().trim().split(" ").map(Number);
  const h = Math.round(widthPx * meta[1] / meta[0]);
  const out = [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, keepNext: true,
    children: [new ImageRun({ type: "png", data: fs.readFileSync(path.join(IMG, file)), transformation: { width: widthPx, height: h },
      altText: { title: caption, description: caption, name: file } })] })];
  if (caption) out.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 },
    children: [new TextRun({ text: caption, italics: true, size: SMALL, font: FONT, color: "555555" })] }));
  return out;
};
const border = { style: BorderStyle.SINGLE, size: 4, color: "A6A6A6" };
const borders = { top: border, bottom: border, left: border, right: border };
const table = (headers, rows, widths) => new Table({
  width: { size: W, type: WidthType.DXA }, columnWidths: widths,
  rows: [headers, ...rows].map((row, i) => new TableRow({
    tableHeader: i === 0, cantSplit: true,
    children: row.map((cell, j) => new TableCell({
      width: { size: widths[j], type: WidthType.DXA }, borders,
      shading: i === 0 ? { type: ShadingType.CLEAR, fill: "FCE4D6", color: "auto" } : undefined,
      margins: { top: 30, bottom: 30, left: 80, right: 80 },
      children: [new Paragraph({ spacing: { after: 0, line: 240 },
        children: [new TextRun({ text: String(cell), size: SMALL, font: FONT, bold: i === 0 })] })],
    })),
  })),
});

const styles = {
  default: { document: { run: { font: FONT, size: BODY } } },
  paragraphStyles: [
    { id: "Title", name: "Title", basedOn: "Normal", run: { font: FONT, size: 34, bold: true, color: "1F3864" },
      paragraph: { spacing: { before: 0, after: 60 }, keepNext: true } },
    { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
      run: { font: FONT, size: 26, bold: true, color: "1F3864" }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 0 } },
    { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
      run: { font: FONT, size: 23, bold: true, color: "2F5597" }, paragraph: { spacing: { before: 100, after: 60 }, keepNext: true, outlineLevel: 1 } },
  ],
};
const numbering = { config: [{ reference: "bul", levels: [
  { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 240 } } } },
  { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 240 } } } }] }] };
const footer = label => new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
  children: [new TextRun({ text: `${label}  ·  page `, size: 16, font: FONT, color: "777777" }),
             new TextRun({ children: [PageNumber.CURRENT], size: 16, font: FONT, color: "777777" })] })] });
const section = (label, children) => ({
  properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } },
  footers: { default: footer(label) }, children,
});

// ============================================================================ PHASE 1-BI REPORT
const report = [
  new Paragraph({ style: "Title", children: [new TextRun("Phase.1.BI.Report - SDI Business Intelligence Dashboard")] }),
  p([r("Data Analytics and Warehousing, Fall 2026  ·  "), b("Group: "), r("Abiha Jawaid (36395), Warisha Athar (36324)  ·  "),
     b("Repository: "), r("github.com/Abiha2004/DAWH_Pharma  ·  "), b("Workbook: "), r("docs/SDI.Excel.BI.xlsx")], { size: 20, after: 120 }),

  h1("1. The SDI problem and what the dashboard must answer"),
  p("Our cold-chain distributor sells through retail pharmacies, hospital pharmacies and e-commerce, and supplies 12 hospitals against monthly "
    + "forecasts. Before this project the data sat in 7 separate files, so management could not answer four basic questions in one place: "
    + "which channels and medicines make money, whether the six warehouses carry enough stock for what is sold, whether hospital forecasts "
    + "match real consumption (and how much demand goes unmet), and which medicines move fast or sit on shelves until they expire. "
    + "The Phase 1-BI dashboard answers exactly these questions, on data that refreshes itself."),
  table(["Stakeholder", "Decision supported", "Dashboard section", "Key KPIs"], [
    ["Commercial director", "Which channel to grow; where promotions pay", "① Channels", "Net revenue, gross margin %, revenue share, discount %"],
    ["Warehouse / supply chain", "Re-balance stock between DCs, capacity", "② Warehouses", "Revenue served, days of cover, capacity %, stockout %, near-expiry %"],
    ["Hospital account manager", "Fix forecasts, prioritise hospitals with unmet demand", "③ Hospitals", "Forecast accuracy, forecast ÷ actual, unfulfilled packs, fill rate"],
    ["Procurement", "Order more fast movers, fewer slow movers", "④ Movers", "Top/bottom 10 medicines by packs, disease area × channel"],
    ["Everyone", "Can I trust that the data is current?", "⑤ Refresh evidence", "Data as of, revenue and packs added per refresh"],
  ], [2100, 3000, 1700, 2838]),

  h1("2. BI architecture and automatic refresh"),
  ...img("bi_architecture.png", 640, "Figure 1 - BI layer: the dashboard reads only the bi schema, which sits on materialized views refreshed by Airflow"),
  bullet([b("Semantic layer (sql/bi/50_bi_semantic_layer.sql): "), r("four business views - bi.v_sales (month × medicine × channel × warehouse), "
    + "bi.v_hospital_demand (month × hospital × medicine), bi.v_warehouse_stock (month × warehouse × medicine) and bi.v_refresh_contribution. "
    + "They join the pre-aggregated mart.mv_* materialized views to the conformed dimensions and give every column a business name.")]),
  bullet([b("Fast: "), r("the views read 4-28k pre-aggregated rows instead of 626k sales facts, so every one of the 21 panel queries returns in about 35-100 ms (measured; sheet 6.Panel.SQL).")]),
  bullet([b("Refresh is part of the pipeline: "), r("sdi_05_query_layer creates/updates the BI layer and refreshes every materialized view CONCURRENTLY "
    + "after each gold load, so the dashboard never shows half-loaded data. Grafana auto-refreshes every 30 s and the time range runs to 'now', "
    + "so a new month appears on every chart without editing anything.")]),
  bullet([b("Two refreshes for the demo: "), r("the refresh calendar was extended - R3 (Mar 2026) and R4 (Apr 2026) are the two live refreshes for Phase 1-BI; "
    + "Phases 2-3 continue with R5-R8. One trigger of sdi_00 runs the whole chain generate → ingest → validate → gold → MVs → BI.")]),

  h1("3. Dashboard design"),
  p("The dashboard (Grafana uid bi-sdi, built as code by scripts/build_bi_dashboard.py) follows a Z/F reading pattern: the header with the five "
    + "business questions and a 'Data as of' card sit at the top, six KPI cards run left to right, and five bands below go from strategic to detail. "
    + "Warehouses get their own band, following the professor's advice that the warehouse matters for every dashboard."),
  bullet([b("Colour has meaning: "), r("light blue → navy gradient = low → high volume or money; light → deep orange = size of a problem "
    + "(unfulfilled demand, stockouts, near-expiry, slow movers). Channels keep fixed colours on every chart. Same meaning = same colour.")]),
  bullet([b("No decoration: "), r("bars start at zero, monthly charts show real months only (no interpolation), ratios are recomputed from sums (never averaged).")]),
  bullet([b("Interactions that work: "), r("Channel, Disease-area and Region filters (multi-select), time range, a Reset-filters link, shared crosshair tooltips, sortable/filterable tables.")]),
  ...img("bi_kpis_channels.png", 620, "Figure 2 - KPI row and section ① (rendered from the same bi views and SQL as the dashboard, data as of Apr 2026)"),

  h1("4. What the dashboard tells us - and how it solves the SDI problem"),
  h2("① Channels: Retail earns 60% of revenue, margins are equal"),
  p("Net revenue is $7.49M (2023 → Apr 2026) at a 23.4% gross margin. Retail pharmacies bring 60%, hospital pharmacies 23% and e-commerce 17%. "
    + "Gross margin is ≈23.4% in every channel, so growth must come from volume, not from moving sales between channels. The stacked monthly bars "
    + "show a strong January peak (≈9.6× an average month), which tells procurement to build cold-chain stock in December."),
  h2("② Warehouses: one small hub carries the most revenue"),
  ...img("bi_warehouses.png", 600, "Figure 3 - Section ②: revenue served, days of cover and near-expiry share per distribution centre"),
  p("New England Cold Chain Hub ships 29% of all revenue while using only 34% of its capacity; Southeast DC ships the least. Days of cover range from "
    + "53 (Southeast) to 73 days (Southern), and Southern DC also has the highest near-expiry share (6.8%) - it holds too much slow stock. "
    + "Action: keep the New England hub topped up and move slow stock out of Southern DC before it expires."),
  h2("③ Hospitals: forecasts are accurate, but 7% of requests are not received"),
  ...img("bi_hospitals.png", 620, "Figure 4 - Section ③: forecast vs actual consumption per month, and unfulfilled demand by disease area"),
  p("Forecast accuracy is 94.1% (WAPE) and forecast ÷ actual is 0.99-1.00 in every disease area, so forecasting is not the problem. "
    + "The fill rate is 92.7%: about 7% of requested packs never arrive. Unfulfilled demand is concentrated in Pain & Inflammatory conditions (1,296 packs) "
    + "and in Pacific University Hospital (1,247 packs, top of the hospital scorecard). Action: review approval rules and lead times for that hospital first."),
  h2("④ Fast vs slow movers"),
  ...img("bi_movers.png", 620, "Figure 5 - Section ④: top and bottom 10 medicines by packs sold, labelled with therapeutic class"),
  p("The fastest mover is ClariMesalaz44 (intestinal anti-inflammatory, 20.3k packs); the slowest are two cold-chain items, the GLP-1 agonist ClariSemaglu09 "
    + "and rapid-acting insulin ClariInsulin08 (≈5k packs each). Cold-chain slow movers have the highest expiry risk, so their order sizes should be cut "
    + "while fast movers keep safety stock - exactly the inventory question Phases 2-3 will deepen."),

  h1("5. Refresh evidence (two live refreshes)"),
  ...img("bi_refresh.png", 600, "Figure 6 - Section ⑤: revenue loaded by each refresh and the dashboard total after R2, R3 and R4"),
  table(["Dashboard KPI", "After R2 (before demo)", "After R3 (Mar 2026)", "After R4 (Apr 2026)"], [
    ["Data as of card", "Feb 2026", "Mar 2026", "Apr 2026"],
    ["Months of sales data", "38", "39", "40"],
    ["Sales transactions", "610,039", "619,051 (+9,012)", "626,721 (+7,670)"],
    ["Net revenue", "$7,313,542", "$7,407,905 (+$94,363)", "$7,491,023 (+$83,118)"],
    ["Packs sold", "725,593", "736,314 (+10,721)", "745,467 (+9,153)"],
    ["Unfulfilled hospital packs", "2,715", "2,776 (+61)", "2,787 (+11)"],
  ], [2700, 2300, 2300, 2338]),
  p("", { after: 40 }),
  p("After each trigger the 'Data as of' card moves one month forward, every monthly chart gains a new bar or point, the KPIs grow by exactly the new month, "
    + "and a new bar appears in the refresh band - with no manual step. The deltas are recomputed with Excel formulas in sheet 11.Refresh.Evidence of SDI.Excel.BI."),
  p([b("Main assumptions: "), r("revenue = net sales after discount; margin and all ratios are computed from sums; forecast accuracy = 1 − WAPE at hospital × medicine × month; "
    + "days of cover = average stock ÷ packs shipped per day; dimension attributes come from the SCD2 version valid at the time of sale; "
    + "sales with an unknown warehouse stay in totals but not in warehouse rankings. The full list is in sheet 13.Assumptions.")]),
];

async function build() {
  const doc = new Document({ creator: "SDI team", title: "Phase.1.BI.Report", styles, numbering,
    sections: [section("Phase.1.BI.Report · SDI", report)] });
  fs.writeFileSync(path.join(__dirname, "..", "Phase.1.BI.Report.docx"), await Packer.toBuffer(doc));
  console.log("written Phase.1.BI.Report");
}
build();
