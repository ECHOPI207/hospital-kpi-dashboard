"""KPI calculations shared by the report script and the Streamlit dashboard.

Each function takes an (optionally filtered) encounter fact table so that the
dashboard slicers and the README numbers use exactly the same logic.
Definitions are documented in KPI_DEFINITIONS.md.
"""

from __future__ import annotations

import pandas as pd

from config import STAR_DIR

PER_THOUSAND = 1_000
TOP_N_CONDITIONS = 10
TOP_PATIENTS = 5  # concentration check: share of readmissions from the top 5 patients


def load_star() -> dict[str, pd.DataFrame]:
    """Load the star-schema CSVs and attach payer and year labels to the fact."""
    names = ("fact_encounters", "fact_conditions", "dim_patient", "dim_date",
             "dim_payer", "dim_organization")
    t = {n: pd.read_csv(STAR_DIR / f"{n}.csv") for n in names}
    fact = t["fact_encounters"].merge(t["dim_payer"], on="payer_id", how="left")
    fact = fact.merge(t["dim_date"][["date_key", "year", "year_month"]], on="date_key", how="left")
    t["fact"] = fact
    return t


def safe_div(numerator: float, denominator: float) -> float:
    """Division that returns NaN instead of raising on an empty filter."""
    return numerator / denominator if denominator else float("nan")


def encounters_by_class_month(fact: pd.DataFrame) -> pd.DataFrame:
    """Encounter counts per month and encounter class."""
    return (fact.groupby(["year_month", "encounter_class"]).size()
            .rename("encounters").reset_index())


def alos(fact: pd.DataFrame) -> dict:
    """Average and median inpatient LOS (days) over plausible stays."""
    stays = fact.loc[fact["los_valid"] == 1, "los_days"]
    return {"alos_days": stays.mean(), "median_los_days": stays.median(),
            "inpatient_stays": int(fact["is_inpatient"].sum()), "stays_in_alos": len(stays)}


def readmission_rate(fact: pd.DataFrame) -> dict:
    """30-day all-cause inpatient-to-inpatient readmission rate."""
    ip = fact[fact["is_inpatient"] == 1]
    eligible, readmits = int(ip["readmit_eligible"].sum()), int(ip["readmit_30d"].sum())
    per_patient = ip.groupby("patient_id")["readmit_30d"].sum().sort_values(ascending=False)
    return {"index_stays": eligible, "readmissions_30d": readmits,
            "readmission_rate": safe_div(readmits, eligible),
            "inpatient_patients": int(ip["patient_id"].nunique()),
            "patients_with_readmission": int((per_patient > 0).sum()),
            "top5_patients_share_of_readmissions":
                safe_div(per_patient.head(TOP_PATIENTS).sum(), readmits)}


def ed_visits_per_1000(fact: pd.DataFrame) -> dict:
    """Emergency visits per 1,000 active patient-years.

    A patient is 'active' in a year if they have any encounter that year.
    """
    patient_years = fact.groupby("year")["patient_id"].nunique().sum()
    ed = int((fact["encounter_class"] == "emergency").sum())
    return {"ed_visits": ed, "active_patient_years": int(patient_years),
            "ed_per_1000_patient_years": PER_THOUSAND * safe_div(ed, patient_years)}


def finance(fact: pd.DataFrame) -> dict:
    """Cost and payer-coverage KPIs per encounter."""
    cost, covered = fact["total_claim_cost"].sum(), fact["payer_coverage"].sum()
    return {"avg_claim_cost": fact["total_claim_cost"].mean(),
            "avg_payer_coverage": fact["payer_coverage"].mean(),
            "avg_patient_cost": fact["patient_cost"].mean(),
            "coverage_rate": safe_div(covered, cost),
            "uninsured_share": (fact["payer_name"] == "NO_INSURANCE").mean()}


def payer_mix(fact: pd.DataFrame) -> pd.DataFrame:
    """Encounter share and coverage rate by payer."""
    g = fact.groupby(["payer_name", "payer_type"]).agg(
        encounters=("encounter_id", "size"), claim_cost=("total_claim_cost", "sum"),
        payer_coverage=("payer_coverage", "sum")).reset_index()
    g["share_of_encounters"] = g["encounters"] / g["encounters"].sum()
    g["coverage_rate"] = g["payer_coverage"] / g["claim_cost"]
    return g.sort_values("encounters", ascending=False).reset_index(drop=True)


def top_conditions(conditions: pd.DataFrame, fact: pd.DataFrame,
                   n: int = TOP_N_CONDITIONS) -> pd.DataFrame:
    """Top SNOMED CT conditions by number of distinct encounters (filtered)."""
    c = conditions[conditions["encounter_id"].isin(fact["encounter_id"])]
    return (c.groupby(["snomed_code", "condition"])["encounter_id"].nunique()
            .rename("encounters").reset_index()
            .sort_values("encounters", ascending=False).head(n).reset_index(drop=True))


def demographics(patients: pd.DataFrame, fact: pd.DataFrame) -> pd.DataFrame:
    """Active patients by age band and gender."""
    p = patients[patients["patient_id"].isin(fact["patient_id"])]
    return (p.groupby(["age_band", "gender"]).size().rename("patients").reset_index())


def yearly_kpis(fact: pd.DataFrame) -> pd.DataFrame:
    """Headline KPIs per calendar year (for trend lines)."""
    rows = []
    for year, f in fact.groupby("year"):
        rows.append({"year": year, "encounters": len(f),
                     "active_patients": f["patient_id"].nunique(),
                     **alos(f), **readmission_rate(f), **ed_visits_per_1000(f), **finance(f)})
    return pd.DataFrame(rows)
