# Hospital KPI Dashboard

[![CI](https://github.com/ECHOPI207/hospital-kpi-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/ECHOPI207/hospital-kpi-dashboard/actions/workflows/ci.yml)

**Live demo:** https://hospital-kpi-mohamed.streamlit.app/

Executive, inpatient and finance KPIs over a star schema — with every KPI defined before it is charted.

## What it does
A Streamlit dashboard (Executive overview / Inpatient & readmissions / Finance & payer mix) over a star schema built from a Synthea export, with a written KPI definition for every number on screen (`KPI_DEFINITIONS.md`), plus a separately-labelled capacity model on a 100,000-admission dataset.

## What this data is

Synthea generates the export, and `src/characterise_data.py` measures what it
generated. Three things govern how far the KPIs below can be read
(`reports/data_characterisation.json`):

- **Inpatient stays are all about one day.** Length of stay runs from a minimum
  of exactly 1.000 days to a median of 1.016 and a 75th percentile of 1.042;
  87.7% of stays are at or under 1.1 days. The code computes length of stay
  straight from the encounter timestamps, with no floor applied — Synthea simply
  issues inpatient encounters almost exactly one day long.
- **Claim cost takes two values.** Across all 29,561 encounters
  `total_claim_cost` is 129.16 (29,379 times) or 77.49 (182 times), and nothing
  else. So every money KPI is a near-constant multiplied by a count.
- **Readmissions come from 18 patients.** 373 readmissions fall on 18 of the
  173 inpatients, one of them readmitted 48 times.

So the KPIs are correctly computed and correctly defined; what they describe is
the generator, not a hospital.

## Key results (executed)
- Window 2010–2019: 29,561 encounters · 1,052 patients · 1,001 organizations (a regional view — labelled as such).
- ALOS **1.05 days** (median 1.016) — Synthea's one-day encounters, not a hospital ALOS, which runs 4–5 days. ED rate **154.8 / 1,000 patient-years**; coverage rate 52.5%; uninsured 18.7%.
- The **top 5 patients account for 50.9% of readmissions** — 5 of the 18 patients who have any readmission at all, so this is Synthea concentrating repeat encounters on a handful of patients rather than the real clinical finding the same number would be in hospital data.
- The 33.8% readmission share is a Synthea artifact and is labelled as one — never presented as hospital reality.
- Finance KPIs (average claim cost 128.84, coverage, payer mix) move with encounter counts only, since claim cost takes two values.
- Capacity layer (separate dataset, labelled modelled): exact census accounting, modelled occupancy 60.2%, High+Critical acuity = 74% of cost — which is cost being assigned by severity in that file, where length of stay is 2.0 / 4.5 / 9.96 / 19.94 days and readmission 0% / 0% / 30.2% / 28.7% by severity, and its ten departments differ by 0.21 days of ALOS and 0.95 points of readmission. Its `case_mix_index` field is the mean of a Low 1 / Medium 2 / High 3 / Critical 4 scale set in `capacity_model/prepare_data.py`, so it is an average severity on this repository's own scale and not a case-mix index built from DRG relative weights; 1.9 there does not mean what a CMI of 1.9 means in hospital reporting.

## Reproduce
```bash
pip install -r requirements.txt
python src/download_data.py       # Synthea export -> data/raw/
python src/build_star_schema.py   # star schema -> data/processed/
python src/run_all.py             # KPI tables + figures
streamlit run app/dashboard.py    # the dashboard
```

## Layout
- `app/dashboard.py` — Streamlit app (3 pages)
- `src/kpis.py`, `src/build_star_schema.py` — KPI engine and dimensional model
- `KPI_DEFINITIONS.md` — numerator/denominator for every KPI
- `powerbi/` — Power BI build guide + DAX measures
- `capacity_model/` — the labelled capacity layer

---

**Author:** Mohamed Mostafa Mohamed — Health & Biomedical Informatics
**Portfolio:** https://echopi207.github.io/biomedical-informatics-portfolio/
