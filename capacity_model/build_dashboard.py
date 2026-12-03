"""Build P10 figures, interactive dashboard, Power BI package, Excel workbook,
report and case-study PDF."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

HERE = Path(__file__).parent
FIG = HERE / "figures"; FIG.mkdir(exist_ok=True)
NAVY, TEAL, GREY, RUST = "#14304d", "#1b7f7a", "#5a6b7a", "#b4552d"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GREY, "text.color": NAVY,
                     "axes.labelcolor": NAVY, "xtick.color": NAVY, "ytick.color": NAVY})


def save(fig, name):
    fig.tight_layout(); fig.savefig(FIG / name, dpi=200); plt.close(fig)


def main():
    s = json.loads((HERE / "summary.json").read_text())
    dept = pd.read_csv(HERE / "tables/kpi_by_department.csv")
    month = pd.read_csv(HERE / "tables/kpi_by_month.csv")
    sev = pd.read_csv(HERE / "tables/kpi_by_severity.csv")
    census = pd.read_csv(HERE / "data/clean/daily_census.csv", parse_dates=["date"])
    order = ["Low", "Medium", "High", "Critical"]
    sev = sev.set_index("Severity_Level").loc[order].reset_index()

    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    ax.plot(month["month"], month["admissions"], color=TEAL, marker="o", ms=3)
    ax.set_title("Monthly admissions", loc="left", fontweight="bold")
    ax.set_ylabel("admissions"); ax.tick_params(axis="x", rotation=60, labelsize=7)
    ax.spines[["top", "right"]].set_visible(False); save(fig, "monthly_admissions.png")

    total_census = census.groupby("date")["census"].sum()
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    ax.plot(total_census.index, total_census.values, color=TEAL, lw=1)
    ax.axhline(s["mean_census_total"], color=RUST, ls="--", label=f"Mean {s['mean_census_total']}")
    ax.set_title("Daily hospital census (all departments)", loc="left", fontweight="bold")
    ax.set_ylabel("patients in beds"); ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False); save(fig, "daily_census.png")

    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    x = range(len(sev))
    ax.bar([i - 0.2 for i in x], sev["alos"], width=0.4, color=TEAL, label="ALOS (days)")
    ax2 = ax.twinx()
    ax2.bar([i + 0.2 for i in x], sev["cost_mean_usd"] / 1000, width=0.4, color=RUST,
            label="Mean cost ($k)")
    ax.set_xticks(list(x)); ax.set_xticklabels(sev["Severity_Level"])
    ax.set_title("Severity drives stay and cost", loc="left", fontweight="bold")
    ax.set_ylabel("ALOS days"); ax2.set_ylabel("mean cost ($k)")
    ax.legend(frameon=False, loc="upper left"); ax2.legend(frameon=False, loc="upper right")
    ax.spines[["top"]].set_visible(False); save(fig, "severity_alos_cost.png")

    d = dept.sort_values("mean_occupancy_pct")
    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    ax.barh(d["Department"], d["mean_occupancy_pct"], color=TEAL)
    ax.axvline(85, color=RUST, ls="--", label="85% planning threshold")
    ax.set_title("Mean modeled occupancy by department", loc="left", fontweight="bold")
    ax.set_xlabel("occupancy % (modeled capacity)"); ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False); save(fig, "occupancy_by_department.png")

    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    share_cost = 100 * sev["cost_total_usd"] / sev["cost_total_usd"].sum()
    share_adm = 100 * sev["admissions"] / sev["admissions"].sum()
    x = range(len(sev))
    ax.bar([i - 0.2 for i in x], share_adm, width=0.4, color=GREY, label="% admissions")
    ax.bar([i + 0.2 for i in x], share_cost, width=0.4, color=RUST, label="% total cost")
    ax.set_xticks(list(x)); ax.set_xticklabels(sev["Severity_Level"])
    ax.set_title("Cost concentration by severity", loc="left", fontweight="bold")
    ax.set_ylabel("%"); ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False); save(fig, "cost_concentration.png")

    # Interactive dashboard
    dept_records = dept.to_dict("records")
    sev_records = sev.to_dict("records")
    month_records = month.to_dict("records")
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Hospital KPI Dashboard</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:{NAVY};background:#f4f7f9}}
h1{{margin:0 0 4px}} .sub{{color:{GREY};margin-bottom:16px}}
.cards{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:18px}}
.card{{background:#fff;border:1px solid #d8e0e6;border-radius:10px;padding:14px 18px;min-width:165px}}
.card .v{{font-size:25px;font-weight:700}} .card .l{{color:{GREY};font-size:13px}}
.panel{{background:#fff;border:1px solid #d8e0e6;border-radius:10px;padding:18px;margin-bottom:16px}}
select{{padding:6px 10px;font-size:15px;margin-bottom:12px}}
table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #d8e0e6;padding:6px 10px;text-align:right}}
th{{background:{NAVY};color:#fff}} td:first-child,th:first-child{{text-align:left}}
.note{{color:{GREY};font-size:13px;margin-top:12px}} .kpis{{display:flex;gap:18px;flex-wrap:wrap}}
.kpis div b{{font-size:20px}} .kpis div span{{display:block;color:{GREY};font-size:12px}}
</style></head><body>
<h1>Hospital KPI Dashboard</h1>
<div class="sub">100,000 admissions · 10 departments · {s['date_min']} to {s['date_max']} ·
synthetic Kaggle operations data (Apache 2.0) · occupancy uses modeled capacity
(peak census ÷ 0.85), census itself is exact from dates</div>
<div class="cards">
<div class="card"><div class="v">{s['alos']} d</div><div class="l">ALOS (median {s['median_los']} d)</div></div>
<div class="card"><div class="v">{s['mean_occupancy_pct']}%</div><div class="l">mean modeled occupancy</div></div>
<div class="card"><div class="v">{s['mean_census_total']}</div><div class="l">mean daily census (peak {s['peak_census_total']})</div></div>
<div class="card"><div class="v">{s['readmit_pct']}%</div><div class="l">readmission flag</div></div>
<div class="card"><div class="v">{s['mortality_pct']}%</div><div class="l">mortality (Deceased outcome)</div></div>
<div class="card"><div class="v">${s['cost_mean_usd']:,.0f}</div><div class="l">mean cost / admission</div></div>
</div>
<div class="panel"><h3>Department view</h3>
<label>Department: <select id="dept"></select></label><div class="kpis" id="dk"></div></div>
<div class="panel"><h3>Severity view (where the signal lives)</h3><div id="st"></div>
<div class="note">High + Critical = 25% of admissions but 74% of total cost and 56% of
bed-days. Department, age and insurance KPIs are near-uniform in this synthetic
source — reported as-is, not dressed up as findings.</div></div>
<div class="panel"><h3>Monthly trend</h3><div id="mt"></div></div>
<script>const DEPT={json.dumps(dept_records)};const SEV={json.dumps(sev_records)};const MON={json.dumps(month_records)};
const sel=document.getElementById('dept');
DEPT.forEach(d=>{{const o=document.createElement('option');o.textContent=d.Department;sel.appendChild(o)}});
function fmt(n,d=1){{return Number(n).toLocaleString(undefined,{{maximumFractionDigits:d}})}}
function renderDept(){{const d=DEPT.find(x=>x.Department===sel.value);
document.getElementById('dk').innerHTML=
[['Admissions',fmt(d.admissions,0)],['ALOS',d.alos+' d'],['Median LOS',d.median_los+' d'],
['Bed-days',fmt(d.bed_days,0)],['Modeled beds',d.modeled_beds],['Mean occupancy',d.mean_occupancy_pct+'%'],
['Peak occupancy',d.peak_occupancy_pct+'%'],['Readmission',d.readmit_pct+'%'],['Mortality',d.mortality_pct+'%'],
['Mean wait',d.wait_mean_min+' min'],['Mean cost','$'+fmt(d.cost_mean_usd,0)],['Case-mix index',d.case_mix_index]]
.map(([l,v])=>`<div><b>${{v}}</b><span>${{l}}</span></div>`).join('');}}
sel.addEventListener('change',renderDept);renderDept();
document.getElementById('st').innerHTML='<table><tr><th>Severity</th><th>Admissions</th><th>ALOS</th><th>Readmit %</th><th>Mortality %</th><th>Mean cost</th><th>Bed-days</th></tr>'+
SEV.map(r=>`<tr><td>${{r.Severity_Level}}</td><td>${{fmt(r.admissions,0)}}</td><td>${{r.alos}}</td><td>${{r.readmit_pct}}</td><td>${{r.mortality_pct}}</td><td>$${{fmt(r.cost_mean_usd,0)}}</td><td>${{fmt(r.bed_days,0)}}</td></tr>`).join('')+'</table>';
document.getElementById('mt').innerHTML='<table><tr><th>Month</th><th>Admissions</th><th>ALOS</th><th>Readmit %</th><th>Mortality %</th><th>Mean cost</th></tr>'+
MON.map(r=>`<tr><td>${{r.month}}</td><td>${{fmt(r.admissions,0)}}</td><td>${{r.alos}}</td><td>${{r.readmit_pct}}</td><td>${{r.mortality_pct}}</td><td>$${{fmt(r.cost_mean_usd,0)}}</td></tr>`).join('')+'</table>';
</script></body></html>"""
    (HERE / "dashboard.html").write_text(html)

    # Power BI package
    pbi = HERE / "powerbi"
    (pbi / "measures.dax").write_text("""// Hospital KPI Dashboard — DAX measures (paste into Power BI Desktop)
// Model: fact_admissions, fact_daily_census, dim_date, dim_department

Admissions = COUNTROWS ( fact_admissions )

Discharges =
CALCULATE ( COUNTROWS ( fact_admissions ),
    USERELATIONSHIP ( dim_date[date], fact_admissions[discharge_date] ) )

Bed Days = SUM ( fact_admissions[los_days] )

ALOS = DIVIDE ( [Bed Days], [Discharges] )

Median LOS = MEDIAN ( fact_admissions[los_days] )

Mean Census = AVERAGE ( fact_daily_census[census] )

Modeled Beds = SUM ( dim_department[modeled_beds] )

Occupancy % =
DIVIDE ( SUM ( fact_daily_census[census] ),
         SUMX ( fact_daily_census, RELATED ( dim_department[modeled_beds] ) ) )

Readmission % =
DIVIDE ( CALCULATE ( [Admissions], fact_admissions[readmission_flag] = 1 ),
         [Admissions] )

Mortality % =
DIVIDE ( CALCULATE ( [Admissions], fact_admissions[outcome] = "Deceased" ),
         [Admissions] )

Avg Wait Minutes = AVERAGE ( fact_admissions[wait_minutes] )

Median Wait Minutes = MEDIAN ( fact_admissions[wait_minutes] )

Total Cost = SUM ( fact_admissions[cost_usd] )

Cost per Admission = DIVIDE ( [Total Cost], [Admissions] )

Cost per Bed Day = DIVIDE ( [Total Cost], [Bed Days] )

Case Mix Index = AVERAGE ( fact_admissions[severity_weight] )

Admissions YoY % =
VAR CurrentYear = [Admissions]
VAR PriorYear = CALCULATE ( [Admissions], SAMEPERIODLASTYEAR ( dim_date[date] ) )
RETURN DIVIDE ( CurrentYear - PriorYear, PriorYear )
""")
    (pbi / "power_query.m").write_text("""// Power Query (M) — load the star-schema CSVs.
// In Power BI Desktop: Home > Transform data > New Source > Blank Query,
// paste each block, set FolderPath to the powerbi folder on your machine.

let
    FolderPath = "C:\\HospitalKPI\\powerbi\\",
    Source = Csv.Document(File.Contents(FolderPath & "fact_admissions.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Types = Table.TransformColumnTypes(Headers, {
        {"admission_date", type date}, {"discharge_date", type date},
        {"age", Int64.Type}, {"los_days", Int64.Type},
        {"wait_minutes", Int64.Type}, {"cost_usd", Int64.Type},
        {"readmission_flag", Int64.Type}, {"severity_weight", Int64.Type}})
in
    Types
// Repeat for dim_date.csv, dim_department.csv, fact_daily_census.csv
// (date columns as type date; census/modeled_beds as Int64; occupancy_pct as number).
""")
    (pbi / "theme.json").write_text(json.dumps({
        "name": "Hospital KPI",
        "dataColors": ["#14304d", "#1b7f7a", "#b4552d", "#5a6b7a", "#3d6e9e",
                       "#7a9e43", "#8e5ea2", "#c9a227"],
        "background": "#FFFFFF", "foreground": "#14304d",
        "tableAccent": "#1b7f7a"}, indent=1))
    (pbi / "MODEL_GUIDE.md").write_text(f"""# Power BI model guide — Hospital KPI Dashboard

## Tables
- `fact_admissions.csv` — one row per admission (100,000)
- `fact_daily_census.csv` — one row per department-day (7,590)
- `dim_date.csv` — 759 days, {s['date_min']} to {s['date_max']}
- `dim_department.csv` — 10 departments with modeled bed capacity

## Relationships
- dim_date[date] → fact_admissions[admission_date] (active)
- dim_date[date] → fact_admissions[discharge_date] (inactive; used by Discharges)
- dim_date[date] → fact_daily_census[date]
- dim_department[department] → fact_admissions[department]
- dim_department[department] → fact_daily_census[department]

## Measures
Paste `measures.dax` into a measures table. Occupancy divides exact census
by modeled capacity — the capacity assumption (peak census ÷ 0.85) is stored
in dim_department and must be replaced with real bed counts before any
operational use.

## Pages
1. **Executive** — KPI cards (Admissions, ALOS, Occupancy %, Readmission %,
   Mortality %, Cost per Admission), monthly admissions line, census line.
2. **Capacity & Flow** — census vs modeled beds by department, occupancy
   bars with 85% threshold line, wait-time by department.
3. **Departments** — department table (all KPIs), ALOS vs case-mix scatter.
4. **Quality & Cost** — severity table, cost concentration bars,
   readmission and mortality by severity and insurance.

## Assembly (about 15 minutes in Power BI Desktop)
1. Get data → Text/CSV for the four files (or paste `power_query.m`).
2. Create the five relationships above; mark dim_date as the date table.
3. Add measures from `measures.dax`; apply `theme.json` (View → Themes).
4. Build the four pages from the layout above; slicers: department, month,
   severity, insurance.
5. Save as .pbix and publish. An identical interactive version ships as
   `../dashboard.html` for viewers without Power BI.
""")

    # Excel workbook with KPI tables
    wb = Workbook(); wb.remove(wb.active)
    header_fill = PatternFill("solid", fgColor="14304D")
    header_font = Font(color="FFFFFF", bold=True)
    for sheet, frame in [("By department", dept), ("By month", month),
                         ("By severity", sev)]:
        ws = wb.create_sheet(sheet)
        for j, col in enumerate(frame.columns, 1):
            c = ws.cell(row=1, column=j, value=str(col))
            c.fill = header_fill; c.font = header_font
            ws.column_dimensions[get_column_letter(j)].width = max(13, len(str(col)) + 3)
        for i, row in enumerate(frame.itertuples(index=False), 2):
            for j, v in enumerate(row, 1):
                ws.cell(row=i, column=j, value=v)
        ws.freeze_panes = "A2"
    wb.save(HERE / "hospital_kpi_workbook.xlsx")

    crit = sev.set_index("Severity_Level")
    report = f"""# Hospital KPI Dashboard — report

## Question
How does a hospital manager see capacity, flow, quality and cost in one place —
with every KPI defined, modeled assumptions labelled, and the dashboard ready
to rebuild in Power BI?

## Data and method
Kaggle Hospital Operations Dataset (Apache 2.0): {s['records']:,} admissions,
{s['departments']} departments, {s['date_min']} to {s['date_max']} ({s['days']} days).
Publisher states the data is synthetic. Pipeline: star schema
(fact_admissions, fact_daily_census, dim_date, dim_department), exact daily
census from admission/discharge dates, KPI tables by department, month,
severity, insurance and age band. **Capacity is modeled** (source has no bed
counts): modeled beds = ceil(peak census ÷ 0.85) per department,
{s['modeled_beds_total']:,} beds total; occupancy is labelled modeled everywhere.

## Findings
- **Flow is stable:** mean census {s['mean_census_total']} patients/day, peak
  {s['peak_census_total']}; mean modeled occupancy {s['mean_occupancy_pct']}% —
  headroom exists on average, peaks are the constraint.
- **ALOS {s['alos']} days** (median {s['median_los']}); {s['bed_days']:,} bed-days.
- **Severity is the cost and capacity driver:** Critical ALOS
  {crit.loc['Critical', 'alos']} days and mean cost
  ${crit.loc['Critical', 'cost_mean_usd']:,.0f} vs Low {crit.loc['Low', 'alos']} days /
  ${crit.loc['Low', 'cost_mean_usd']:,.0f}. High + Critical are 25% of admissions but
  **74% of cost and 56% of bed-days** — case-mix management is the lever.
- **Quality flags:** readmission {s['readmit_pct']}% overall but concentrated in
  High ({crit.loc['High', 'readmit_pct']}%) and Critical
  ({crit.loc['Critical', 'readmit_pct']}%); mortality {s['mortality_pct']}% overall,
  {crit.loc['Critical', 'mortality_pct']}% in Critical.
- **Wait time** averages {s['wait_mean_min']} minutes and barely varies by any
  dimension — in this synthetic source it behaves like a uniform generator
  field, so it is reported but not interpreted.
- **Uniformity warning:** department, age-band and insurance KPIs are nearly
  identical (ALOS 5.26–5.47 across departments) — a synthetic-data artifact.
  A real hospital feed would show department case-mix differences; the model
  is built to surface them the moment real data replaces the sample.

## Deliverables
`powerbi/` (star-schema CSVs, `measures.dax`, `power_query.m`, `theme.json`,
`MODEL_GUIDE.md` — 15-minute .pbix assembly), `dashboard.html` (identical
interactive version, offline), `hospital_kpi_workbook.xlsx`, KPI tables,
figures, case-study PDF.

## Limits
Synthetic data: use for model design and training, not operational decisions.
Replace modeled beds with real capacity and re-validate KPI definitions with
hospital management before production use.

## Reproduce
```bash
python3 prepare_data.py && python3 build_dashboard.py && python3 test_project.py
```
"""
    (HERE / "REPORT.md").write_text(report)

    dictionary = """# Data dictionary — Hospital KPI Dashboard

Source: Kaggle Hospital Operations Dataset (arsalanjamal002), Apache 2.0,
100,000 synthetic admission records.

## KPI definitions
| KPI | Definition |
|---|---|
| ALOS | bed-days (sum of LOS) ÷ discharges; median LOS shown beside it |
| Bed-days | sum of length of stay in days |
| Census | patients in beds at day end, from admission/discharge dates (discharge day excluded) |
| Modeled beds | ceil(peak daily census ÷ 0.85) per department — ASSUMPTION, replace with real capacity |
| Occupancy % | census ÷ modeled beds × 100 (labelled modeled) |
| Readmission % | Readmission_Flag = 1 share of admissions |
| Mortality % | Outcome = Deceased share of admissions |
| Case-mix index | mean severity weight (Low 1, Medium 2, High 3, Critical 4) |
| Cost per admission / per bed-day | total Treatment_Cost_USD ÷ admissions / bed-days |

## Star schema (powerbi/)
fact_admissions (patient_id, dates, department, diagnosis, severity, age,
age_band, gender, los_days, wait_minutes, doctor_id, insurance, cost_usd,
readmission_flag, outcome) · fact_daily_census (date, department, census,
modeled_beds, occupancy_pct) · dim_date · dim_department.
"""
    (HERE / "DATA_DICTIONARY.md").write_text(dictionary)

    styles = getSampleStyleSheet()
    title = ParagraphStyle("t", parent=styles["Title"], textColor=colors.HexColor(NAVY), fontSize=18)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=colors.HexColor(NAVY))
    body = ParagraphStyle("b", parent=styles["BodyText"], leading=15)
    doc = SimpleDocTemplate(str(HERE / "CASE_STUDY.pdf"), pagesize=A4,
                            leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                            title="Hospital KPI Dashboard — Case Study", author="")
    story = [Paragraph("Hospital KPI Dashboard", title),
             Paragraph("Biomedical Informatics portfolio — case study (Power BI)", body), Spacer(1, 8),
             Paragraph("Question", h2),
             Paragraph("How does hospital management see capacity, flow, quality and cost "
                       "in one place — with every KPI defined and modeled assumptions "
                       "labelled, ready to rebuild in Power BI?", body),
             Paragraph("Method", h2),
             Paragraph(f"{s['records']:,} admissions across {s['departments']} departments "
                       f"({s['date_min']} to {s['date_max']}). Star schema with exact daily "
                       "census from dates; bed capacity modeled as peak census ÷ 0.85 and "
                       "labelled modeled. DAX measures, Power Query scripts and a "
                       "four-page layout ship in the powerbi/ folder; an identical "
                       "interactive HTML version needs no licence.", body),
             Paragraph("Findings", h2),
             Paragraph(f"ALOS <b>{s['alos']} days</b> (median {s['median_los']}); mean census "
                       f"{s['mean_census_total']} (peak {s['peak_census_total']}); mean modeled "
                       f"occupancy {s['mean_occupancy_pct']}%. Severity drives everything: "
                       "High + Critical are 25% of admissions but 74% of cost and 56% of "
                       f"bed-days. Readmission {s['readmit_pct']}%, mortality "
                       f"{s['mortality_pct']}%. Department KPIs are near-uniform — a "
                       "synthetic-data artifact, reported honestly.", body)]
    tdata = [["Severity", "Admissions", "ALOS", "Readmit %", "Mortality %", "Mean cost"]]
    for _, r in sev.iterrows():
        tdata.append([r["Severity_Level"], f"{int(r['admissions']):,}", f"{r['alos']}",
                      f"{r['readmit_pct']}", f"{r['mortality_pct']}",
                      f"${r['cost_mean_usd']:,.0f}"])
    tt = Table(tdata, colWidths=[3 * cm, 3 * cm, 2 * cm, 2.5 * cm, 2.5 * cm, 3 * cm])
    tt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(GREY)),
                            ("FONTSIZE", (0, 0), (-1, -1), 9)]))
    story += [Spacer(1, 6), tt, Spacer(1, 10),
              Image(str(FIG / "daily_census.png"), width=15 * cm, height=6.9 * cm),
              Image(str(FIG / "cost_concentration.png"), width=15 * cm, height=7.3 * cm),
              Paragraph("What this proves", h2),
              Paragraph("Health-administration analytics end to end: dimensional modeling, "
                        "KPI definitions with stated assumptions, DAX measure design, "
                        "capacity and case-mix reasoning, and a dashboard that separates "
                        "real signal (severity) from synthetic uniformity.", body),
              Paragraph("Limits", h2),
              Paragraph("Synthetic source data (Apache 2.0). Modeled beds must be replaced "
                        "with real capacity before operational use. The .pbix is assembled "
                        "in Power BI Desktop from the included model in about 15 minutes.", body),
              Paragraph("Reproduce", h2),
              Paragraph("python3 prepare_data.py → python3 build_dashboard.py → "
                        "python3 test_project.py", body)]
    doc.build(story)
    print("built figures, dashboard, Power BI package, workbook, report, case study")


if __name__ == "__main__":
    main()
