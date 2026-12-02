# KPI Definitions

**Data:** Synthea™ synthetic sample (April 2020 release). **Synthetic data, no real patients.**
**Scope:** encounters with `START` from 2010-01-01 to 2019-12-31 (UTC) across all 1,001 simulated Massachusetts organizations used in that period. Numbers describe a simulated *regional health system*, not one hospital.
**Single source of truth:** every formula below is implemented once in [`src/kpis.py`](src/kpis.py) and reused by the report script, the Streamlit dashboard and (as DAX) the Power BI guide.

| # | KPI | Formula | Numerator | Denominator | Unit | Caveat |
|---|---|---|---|---|---|---|
| 1 | Encounters by class per month | `COUNT(encounter_id)` grouped by `year_month`, `encounter_class` | encounters | – | count | Synthea classes: wellness, ambulatory, outpatient, urgentcare, emergency, inpatient |
| 2 | Average length of stay (ALOS) | `AVG(los_days)` where class = inpatient and 0 ≤ LOS ≤ 30 days | Σ LOS days of plausible inpatient stays | number of plausible inpatient stays | days | LOS = (STOP − START) in fractional days. 1 stay > 30 days (74 days) is reported as a data-quality exception and excluded. Median also shown. |
| 3 | 30-day readmission rate | readmissions ÷ eligible index stays | index inpatient stays whose patient's **next inpatient START** is 0–30 days after the index STOP | inpatient index stays, excluding stays where the patient died on or before discharge | % | All-cause, same patient, any organization. Planned or recurring admissions **cannot** be separated in Synthea, so the rate is not comparable to CMS measures. Overlapping stays (next START before STOP) are not counted. Follow-up uses data up to 2020-04-28, so December 2019 discharges have a full 30 days. |
| 3b | Readmission concentration | readmissions from the 5 patients with most readmissions ÷ all readmissions | as stated | as stated | % | Shows whether the rate is driven by a few patients |
| 4 | Emergency visits per 1,000 patient-years | ED encounters ÷ active patient-years × 1,000 | encounters with class = emergency | Σ over years of distinct patients with ≥ 1 encounter that year | per 1,000 patient-years | The denominator counts only patients *seen* that year, not an enrolled population |
| 5a | Average claim cost per encounter | `AVG(total_claim_cost)` | Σ claim cost | encounters | USD | **In this release 99.4% of encounters cost exactly $129.16** (2 distinct values in total). The cost KPI is shown for completeness but carries no management signal. |
| 5b | Average payer coverage per encounter | `AVG(payer_coverage)` | Σ payer coverage | encounters | USD | – |
| 5c | Coverage rate | Σ payer coverage ÷ Σ claim cost | Σ payer coverage | Σ claim cost | % | Weighted by cost, not a mean of per-encounter ratios |
| 5d | Average patient out-of-pocket cost | `AVG(total_claim_cost − payer_coverage)` | Σ (cost − coverage) | encounters | USD | Derived; Synthea has no separate patient-payment field in this release |
| 6 | Payer mix | encounters per payer ÷ all encounters | encounters with payer *p* | all encounters | % | `NO_INSURANCE` is a payer row in Synthea and is grouped as "Uninsured". Payer type: Medicare, Medicaid and Dual Eligible = Public; others = Private |
| 7 | Top 10 conditions by encounter volume | `COUNT(DISTINCT encounter_id)` per SNOMED CT condition | encounters at which the condition was recorded | – | count | Synthea records a condition at its **onset** encounter, so this counts new diagnoses, not every visit for a chronic condition. Codes are **SNOMED CT** |
| 8 | Patient demographics | `COUNT(DISTINCT patient_id)` by age band × gender | active patients in the filter | – | count | Age as of 2019-12-31, or at death if earlier. Bands: 0–17, 18–34, 35–49, 50–64, 65–79, 80+ |
| – | Bed occupancy | **Omitted** | – | – | – | Synthea provides no bed capacity. Any occupancy figure would require an invented capacity assumption |
