# Hospital KPI Dashboard

[![CI](https://github.com/ECHOPI207/hospital-kpi-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/ECHOPI207/hospital-kpi-dashboard/actions/workflows/ci.yml)

**Live demo:** https://hospital-kpi-mohamed.streamlit.app/

Executive, inpatient and finance KPIs over a star schema — with every KPI defined before it is charted.

## What it does
A Streamlit dashboard (Executive overview / Inpatient & readmissions / Finance & payer mix) over a star schema built from a Synthea export, with a written KPI definition for every number on screen (`KPI_DEFINITIONS.md`), plus a separately-labelled capacity model on a 100,000-admission dataset.

## Key results (executed)
- Window 2010–2019: 29,561 encounters · 1,052 patients · 1,001 organizations (a regional view — labelled as such).
- ALOS **1.05 days** (median 1.016); ED rate **154.8 / 1,000 patient-years**; coverage rate 52.5%; uninsured 18.7%.
- Concentration finding: the **top 5 patients account for 50.9% of readmissions**.
- The 33.8% readmission share is a Synthea artifact and is labelled as one — never presented as hospital reality.
- Capacity layer (separate dataset, labelled modelled): exact census accounting, modelled occupancy 60.2%, High+Critical acuity = 74% of cost.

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
