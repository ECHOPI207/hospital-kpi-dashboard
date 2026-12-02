# Power BI Build Guide

> **Status: honest note.** Power BI Desktop was not available on the author's machine, so this guide and [`measures.dax`](measures.dax) were written but **not executed in Power BI**. The same KPIs are implemented and verified in Python ([`src/kpis.py`](../src/kpis.py)) and in the Streamlit dashboard. After you build the report, compare the card values with `reports/kpi_results.json` as an acceptance test (expected values are in step 7).

**Data: Synthetic, Synthea™.** Every page must carry the footer *"Synthetic data - Synthea(TM) sample, April 2020. No real patients. Not for clinical use."*

## 1. Get the data
```powershell
python src/download_data.py
python src/run_all.py      # writes data/processed/star_schema/*.csv
```

## 2. Load the tables
*Home → Get data → Text/CSV*, then load all six files from `data/processed/star_schema/`:

| Table | Grain | Key |
|---|---|---|
| `fact_encounters` | 1 row per encounter (2010–2019) | `encounter_id` |
| `fact_conditions` | 1 row per condition recorded at an encounter | `encounter_id` (FK) |
| `dim_patient` | 1 row per patient (no names, SSN or address) | `patient_id` |
| `dim_date` | 1 row per calendar day, 2010-01-01 to 2019-12-31 | `date_key` |
| `dim_payer` | 10 payers | `payer_id` |
| `dim_organization` | 1,119 organizations | `organization_id` |

In Power Query, check these types:
- `start_ts`, `stop_ts`: Date/Time
- `date`: Date
- `date_key`, `year`, `month`, `is_inpatient`, `los_valid`, `readmit_eligible`, `readmit_30d`: Whole number
- `los_days`: Decimal
- the three cost columns: Fixed decimal (currency)
- `snomed_code`: **Text** (SNOMED CT identifiers are codes, not numbers)

## 3. Data model (Model view)
Create these relationships, all **many-to-one, single direction**, filtering from dimension to fact:

```
dim_date[date_key]                1 ──< * fact_encounters[date_key]
dim_patient[patient_id]           1 ──< * fact_encounters[patient_id]
dim_payer[payer_id]               1 ──< * fact_encounters[payer_id]
dim_organization[organization_id] 1 ──< * fact_encounters[organization_id]
fact_encounters[encounter_id]     1 ──< * fact_conditions[encounter_id]
```
- Do **not** relate `fact_conditions` directly to `dim_date` or `dim_patient`. It is filtered through `fact_encounters`, which keeps a single filter path and avoids ambiguity.
- Select `dim_date` → *Table tools → Mark as date table* → column `date`.
- Sort `dim_date[month_name]` by `dim_date[month]`.
- Sort `dim_patient[age_band]` by a helper column: `Age Order = VALUE(LEFT(dim_patient[age_band], FIND("-", dim_patient[age_band] & "-") - 1))`, or use 80 for "80+".
- Hide all key columns in Report view.

## 4. Measures
Create an empty table `_Measures` (*Enter data → OK*), then paste every measure from [`measures.dax`](measures.dax). Format the measures:
- `Readmission Rate 30d`, `Coverage Rate`, `Uninsured Share`, `Payer Share of Encounters`, `Top5 Patients Readmission Share`: Percentage, 1 decimal
- `ALOS (days)`, `Median LOS (days)`: Decimal, 2 decimals
- Cost measures: Currency, 2 decimals

## 5. Theme and design rules
- **Colors (fixed per entity on every page):**
  - Encounter class: ambulatory `#257de0`, wellness `#f47230`, outpatient `#00b894`, urgentcare `#f2a600`, emergency `#ee7fac`, inpatient `#008a17`
  - Payer type: Public `#257de0`, Private `#00b894`, Uninsured `#f47230`
  - Single-series charts: `#257de0`
- Titles **state the insight**. Bind the title to a measure (*Format → Title → fx → Field value*), e.g. `Title Readmission`, `Title Payer Mix`.
- One y-axis per chart (no dual axes). Light grey gridlines, no 3-D, no pie charts with more than 4 slices.
- Footer: a text box (or a card bound to `Footer Text`) at the bottom of every page.
- A **"SYNTHETIC DATA - Synthea"** banner at the top of every page.

## 6. Pages
Sync these three slicers across all pages (*View → Sync slicers*):
- **Year:** `dim_date[year]`, between-style
- **Encounter class:** `fact_encounters[encounter_class]`, dropdown, multi-select
- **Payer:** `dim_payer[payer_name]`, dropdown, multi-select

### Page 1: Executive Overview
| Visual | Fields |
|---|---|
| 6 KPI cards | `Encounters`, `Active Patients`, `ALOS (days)`, `Readmission Rate 30d`, `ED Visits per 1,000 Patient-Years`, `Coverage Rate` |
| Line chart (trend) | X: `dim_date[year]` (or `year_month`); Y: `Encounters`; Legend: `encounter_class` |
| Bar chart (horizontal) | Y: `fact_conditions[condition]`; X: `Condition Encounters`; Filter: Top N = 10 by `Condition Encounters`; tooltip `snomed_code` |
| Clustered column | X: `dim_patient[age_band]`; Y: `Active Patients`; Legend: `dim_patient[gender]` |

### Page 2: Inpatient & Readmissions
| Visual | Fields |
|---|---|
| 6 KPI cards | `Inpatient Stays`, `ALOS (days)`, `Median LOS (days)`, `Readmission Rate 30d`, `Patients With Readmission`, `Top5 Patients Readmission Share` |
| Column chart | X: `dim_date[year]`; Y: `Readmission Rate 30d`; title = `Title Readmission` |
| Column chart (concentration) | X: `fact_encounters[patient_id]` (sorted by `Readmissions 30d` desc, Top N 20, axis labels hidden); Y: `Readmissions 30d` |
| Histogram | Create a group on `los_days` with bin size 0.25 (filter `los_valid = 1`); Y: count |

### Page 3: Finance & Payer Mix
| Visual | Fields |
|---|---|
| 5 KPI cards | `Avg Claim Cost`, `Avg Payer Coverage`, `Coverage Rate`, `Avg Out-of-Pocket`, `Uninsured Share` |
| Text box (amber) | "Data-quality note: 99.4% of encounters carry the same claim cost ($129.16); cost differences are not meaningful." |
| Bar chart (horizontal) | Y: `dim_payer[payer_name]`; X: `Payer Share of Encounters`; Legend: `payer_type`; sort descending |
| Bar chart (horizontal) | Y: `dim_payer[payer_name]` (filter `payer_type <> "Uninsured"`); X: `Coverage Rate`; sort ascending |

Do **not** add bed occupancy. The data has no bed capacity (see KPI_DEFINITIONS.md).

## 7. Acceptance test (no slicers applied)
These values come from `reports/kpi_results.json`:

| Measure | Expected |
|---|---|
| Encounters | 29,561 |
| Active Patients | 1,052 |
| Inpatient Stays | 1,105 |
| ALOS (days) | 1.05 |
| Readmission Rate 30d | 33.8% (373 / 1,102) |
| Patients With Readmission | 18 |
| ED Visits per 1,000 Patient-Years | 154.8 |
| Coverage Rate | 52.5% |
| Uninsured Share | 18.7% |

Save the file as `powerbi/hospital_kpi_dashboard.pbix` and export screenshots of each page to `reports/figures/`.
