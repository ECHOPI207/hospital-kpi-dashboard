"""Hospital Operations KPI Dashboard (Streamlit), the Power BI fallback.

Run from the project folder:  streamlit run app/dashboard.py
Pages are also addressable by URL: ?page=overview | inpatient | finance
All KPI logic lives in src/kpis.py (shared with the report script).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import kpis  # noqa: E402
from config import SYNTHETIC_FOOTER  # noqa: E402

PAGES = {"overview": "1 · Executive overview", "inpatient": "2 · Inpatient & readmissions",
         "finance": "3 · Finance & payer mix"}
# Fixed categorical order (validated palette slots 1-6); colour follows the entity.
CLASS_COLORS = {"ambulatory": "#257de0", "wellness": "#f47230", "outpatient": "#00b894",
                "urgentcare": "#f2a600", "emergency": "#ee7fac", "inpatient": "#008a17"}
PAYER_TYPE_COLORS = {"Public": "#257de0", "Private": "#00b894", "Uninsured": "#f47230"}
GENDER_COLORS = {"F": "#257de0", "M": "#f47230"}
PRIMARY = "#257de0"
CHART_HEIGHT = 340
LOS_BIN_DAYS = 0.25
CARDS_PER_ROW = 3
LABELS = {"share_of_encounters": "Share of encounters", "payer_name": "", "coverage_rate":
          "Coverage rate (Σ coverage ÷ Σ cost)", "encounters": "Encounters", "condition": "",
          "age_band": "Age band (years)", "patients": "Patients", "year": "", "rate":
          "30-day readmission rate", "los_days": "Length of stay (days)",
          "readmissions": "30-day readmissions", "patient": "Patient (ranked)",
          "encounter_class": "Class", "payer_type": "Payer type", "gender": "Gender"}


@st.cache_data
def load() -> dict[str, pd.DataFrame]:
    """Load the star schema once per session."""
    return kpis.load_star()


def pct(x: float) -> str:
    return "–" if pd.isna(x) else f"{100 * x:.1f}%"


def num(x: float, digits: int = 0) -> str:
    return "–" if pd.isna(x) else f"{x:,.{digits}f}"


def style(fig, title: str):
    """Insight-stating title, readable axis labels, recessive axes, consistent height."""
    fig.for_each_xaxis(lambda a: a.update(title_text=LABELS.get(a.title.text, a.title.text)))
    fig.for_each_yaxis(lambda a: a.update(title_text=LABELS.get(a.title.text, a.title.text)))
    fig.update_layout(title={"text": title, "x": 0, "font": {"size": 15}}, height=CHART_HEIGHT,
                      margin={"l": 10, "r": 10, "t": 50, "b": 10}, plot_bgcolor="white",
                      legend_title_text="", bargap=0.25)
    fig.update_xaxes(showgrid=False, linecolor="#e6e6e6")
    fig.update_yaxes(gridcolor="#e6e6e6", zeroline=False)
    return fig


def sidebar_filters(fact: pd.DataFrame) -> pd.DataFrame:
    """Page picker plus year, encounter-class and payer slicers."""
    current = st.query_params.get("page", "overview")
    keys = list(PAGES)
    page = st.sidebar.radio("Page", keys, index=keys.index(current) if current in keys else 0,
                            format_func=PAGES.get)
    st.query_params["page"] = page
    years = sorted(fact["year"].unique())
    y0, y1 = st.sidebar.select_slider("Year", options=years, value=(years[0], years[-1]))
    classes = st.sidebar.multiselect("Encounter class", sorted(fact["encounter_class"].unique()))
    payers = st.sidebar.multiselect("Payer", sorted(fact["payer_name"].unique()))
    st.sidebar.caption("Empty class / payer selection = all.")
    f = fact[fact["year"].between(y0, y1)]
    if classes:
        f = f[f["encounter_class"].isin(classes)]
    if payers:
        f = f[f["payer_name"].isin(payers)]
    st.session_state["page"] = page
    return f


def cards(items: list[tuple[str, str, str]]) -> None:
    """KPI cards (label, value, help text), wrapped CARDS_PER_ROW per row."""
    for start in range(0, len(items), CARDS_PER_ROW):
        row = items[start:start + CARDS_PER_ROW]
        for col, (label, value, help_text) in zip(st.columns(CARDS_PER_ROW), row):
            col.metric(label, value, help=help_text, border=True)


def page_overview(f: pd.DataFrame, t: dict) -> None:
    a, r, e, fin = kpis.alos(f), kpis.readmission_rate(f), kpis.ed_visits_per_1000(f), kpis.finance(f)
    cards([("Encounters", num(len(f)), "All encounter classes in filter"),
           ("Active patients", num(f["patient_id"].nunique()), "Distinct patients with ≥1 encounter"),
           ("ALOS (days)", num(a["alos_days"], 2), "Inpatient stays ≤ 30 days"),
           ("30-day readmission", pct(r["readmission_rate"]), "Inpatient → inpatient, same patient"),
           ("ED visits / 1,000 pt-yrs", num(e["ed_per_1000_patient_years"], 1), "Per active patient-year"),
           ("Coverage rate", pct(fin["coverage_rate"]), "Σ payer coverage ÷ Σ claim cost")])

    yearly = f.groupby(["year", "encounter_class"]).size().rename("encounters").reset_index()
    top_class = yearly.groupby("encounter_class")["encounters"].sum().idxmax() if len(yearly) else "–"
    fig = px.line(yearly, x="year", y="encounters", color="encounter_class",
                  color_discrete_map=CLASS_COLORS, markers=True)
    fig.update_traces(line_width=2)
    st.plotly_chart(style(fig, f"{top_class.capitalize()} care drives volume; "
                               "encounters per year by class"), use_container_width=True)

    left, right = st.columns(2)
    cond = kpis.top_conditions(t["fact_conditions"], f)
    if len(cond):
        fig = px.bar(cond.iloc[::-1], x="encounters", y="condition", orientation="h",
                     color_discrete_sequence=[PRIMARY], hover_data=["snomed_code"])
        left.plotly_chart(style(fig, f"Top diagnosis: {cond.iloc[0]['condition']} "
                                     "(SNOMED CT, new diagnoses)"), use_container_width=True)
    demo = kpis.demographics(t["dim_patient"], f)
    if len(demo):
        biggest = demo.groupby("age_band", observed=True)["patients"].sum().idxmax()
        fig = px.bar(demo, x="age_band", y="patients", color="gender", barmode="group",
                     color_discrete_map=GENDER_COLORS,
                     category_orders={"age_band": ["0-17", "18-34", "35-49", "50-64", "65-79", "80+"]})
        right.plotly_chart(style(fig, f"Largest patient group: age {biggest}"),
                           use_container_width=True)


def page_inpatient(f: pd.DataFrame) -> None:
    ip = f[f["is_inpatient"] == 1]
    a, r = kpis.alos(f), kpis.readmission_rate(f)
    cards([("Inpatient stays", num(a["inpatient_stays"]), "Encounter class = inpatient"),
           ("ALOS (days)", num(a["alos_days"], 2), "Mean, stays ≤ 30 days"),
           ("Median LOS (days)", num(a["median_los_days"], 2), "Stays ≤ 30 days"),
           ("30-day readmission", pct(r["readmission_rate"]), "Readmissions ÷ eligible index stays"),
           ("Patients with a readmission", f"{r['patients_with_readmission']} of {r['inpatient_patients']}",
            "Distinct inpatients"),
           ("Top-5 patients' share", pct(r["top5_patients_share_of_readmissions"]),
            "Share of all readmissions from the 5 most-readmitted patients")])
    if ip.empty:
        st.info("No inpatient stays in this filter.")
        return
    left, right = st.columns(2)
    by_year = ip.groupby("year").agg(stays=("readmit_eligible", "sum"),
                                     readmits=("readmit_30d", "sum")).reset_index()
    by_year["rate"] = by_year["readmits"] / by_year["stays"]
    fig = px.bar(by_year, x="year", y="rate", color_discrete_sequence=[PRIMARY],
                 hover_data=["stays", "readmits"])
    fig.update_yaxes(tickformat=".0%")
    worst = by_year.loc[by_year["rate"].idxmax()]
    left.plotly_chart(style(fig, f"Readmission rate peaked in {int(worst['year'])} "
                                 f"({pct(worst['rate'])})"), use_container_width=True)

    per_patient = (ip.groupby("patient_id")["readmit_30d"].sum().sort_values(ascending=False))
    per_patient = per_patient[per_patient > 0].reset_index(drop=True)
    conc = pd.DataFrame({"patient": [f"P{i + 1}" for i in range(len(per_patient))],
                         "readmissions": per_patient.values})
    fig = px.bar(conc, x="patient", y="readmissions", color_discrete_sequence=[PRIMARY])
    right.plotly_chart(style(fig, f"{len(conc)} patients account for every readmission "
                                  "(anonymised rank)"), use_container_width=True)

    valid = ip[ip["los_valid"] == 1]
    fig = px.histogram(valid, x="los_days", nbins=int(valid["los_days"].max() / LOS_BIN_DAYS) + 1,
                       color_discrete_sequence=[PRIMARY])
    st.plotly_chart(style(fig, f"Most stays are short: median {num(a['median_los_days'], 2)} days"),
                    use_container_width=True)


def page_finance(f: pd.DataFrame) -> None:
    fin = kpis.finance(f)
    cards([("Avg claim cost", f"${num(fin['avg_claim_cost'], 2)}", "Flat in this Synthea release"),
           ("Avg payer coverage", f"${num(fin['avg_payer_coverage'], 2)}", "Per encounter"),
           ("Coverage rate", pct(fin["coverage_rate"]), "Σ coverage ÷ Σ cost"),
           ("Avg out-of-pocket", f"${num(fin['avg_patient_cost'], 2)}", "Cost − coverage"),
           ("Uninsured encounters", pct(fin["uninsured_share"]), "Payer = NO_INSURANCE")])
    st.warning("Data-quality note: 99.4% of encounters in this Synthea release carry the same "
               "claim cost ($129.16), so cost differences are not meaningful. "
               "Coverage and payer mix do vary.")
    mix = kpis.payer_mix(f)
    if mix.empty:
        return
    left, right = st.columns(2)
    fig = px.bar(mix, x="share_of_encounters", y="payer_name", orientation="h",
                 color="payer_type", color_discrete_map=PAYER_TYPE_COLORS,
                 hover_data=["encounters"],
                 category_orders={"payer_name": mix["payer_name"].tolist()})
    fig.update_xaxes(tickformat=".0%")
    lead = mix.iloc[0]
    left.plotly_chart(style(fig, f"{lead['payer_name']} is the largest payer group "
                                 f"({pct(lead['share_of_encounters'])} of encounters)"),
                      use_container_width=True)
    insured = mix[mix["payer_type"] != "Uninsured"].sort_values("coverage_rate")
    fig = px.bar(insured, x="coverage_rate", y="payer_name", orientation="h",
                 color="payer_type", color_discrete_map=PAYER_TYPE_COLORS,
                 category_orders={"payer_name": insured["payer_name"].tolist()})
    fig.update_xaxes(tickformat=".0%", range=[0, 1])
    if len(insured):
        low = insured.iloc[0]
        right.plotly_chart(style(fig, f"Lowest coverage among insurers: {low['payer_name']} "
                                      f"({pct(low['coverage_rate'])})"), use_container_width=True)


def main() -> None:
    st.set_page_config(page_title="Hospital KPI Dashboard (synthetic)", layout="wide")
    t = load()
    f = sidebar_filters(t["fact"])
    page = st.session_state["page"]
    st.title("Hospital Operations KPI Dashboard")
    st.info("**SYNTHETIC DATA: Synthea™.** No real patients. "
            "Regional view across simulated Massachusetts organizations, 2010–2019.")
    st.subheader(PAGES[page])
    if f.empty:
        st.warning("No encounters match the current filters.")
    else:
        {"overview": lambda: page_overview(f, t), "inpatient": lambda: page_inpatient(f),
         "finance": lambda: page_finance(f)}[page]()
    st.divider()
    st.caption(SYNTHETIC_FOOTER + " KPI definitions: KPI_DEFINITIONS.md")


main()
