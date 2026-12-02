"""Build a Power BI-ready star schema from the raw Synthea CSV files.

Output (data/processed/star_schema/):
  fact_encounters.csv   one row per encounter in the analysis window
  fact_conditions.csv   one row per condition recorded at an in-window encounter
  dim_patient.csv       de-identified patient attributes (no names, SSN, address)
  dim_date.csv          continuous calendar covering the window
  dim_payer.csv, dim_organization.csv
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from config import (AGE_BINS, AGE_LABELS, AGE_REFERENCE_DATE, MAX_PLAUSIBLE_LOS_DAYS,
                    RAW_DIR, READMISSION_DAYS, STAR_DIR, WINDOW_END, WINDOW_START)

SECONDS_PER_DAY = 86_400


def load_raw() -> dict[str, pd.DataFrame]:
    """Read the five source tables used by the dashboard."""
    names = ("patients", "encounters", "organizations", "payers", "conditions")
    return {n: pd.read_csv(RAW_DIR / f"{n}.csv") for n in names}


def add_readmission_flags(enc: pd.DataFrame, patients: pd.DataFrame) -> pd.DataFrame:
    """Flag inpatient index stays followed by another inpatient START within 30 days.

    Uses *all* inpatient encounters in the file (to 2020-04-28) to look forward,
    so index discharges up to 2019-12-31 have a complete 30-day follow-up.
    Index stays where the patient died on or before discharge are not eligible.
    """
    ip = enc[enc["encounter_class"] == "inpatient"].sort_values(["patient_id", "start_ts"])
    next_start = ip.groupby("patient_id")["start_ts"].shift(-1)
    gap_days = (next_start - ip["stop_ts"]).dt.total_seconds() / SECONDS_PER_DAY
    death = ip["patient_id"].map(patients.set_index("Id")["DEATHDATE"])
    died_in_stay = pd.to_datetime(death).dt.tz_localize("UTC") <= ip["stop_ts"].dt.floor("D")
    flags = pd.DataFrame({
        "readmit_eligible": (~died_in_stay).astype(int),
        "readmit_30d": ((gap_days >= 0) & (gap_days <= READMISSION_DAYS) & ~died_in_stay).astype(int),
    }, index=ip.index)
    out = enc.join(flags)
    out[["readmit_eligible", "readmit_30d"]] = out[["readmit_eligible", "readmit_30d"]].fillna(0).astype(int)
    return out


def build_fact_encounters(raw: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Typed, windowed encounter fact table with LOS and cost measures."""
    e = raw["encounters"].rename(columns={
        "Id": "encounter_id", "PATIENT": "patient_id", "ORGANIZATION": "organization_id",
        "PAYER": "payer_id", "ENCOUNTERCLASS": "encounter_class", "CODE": "snomed_code",
        "DESCRIPTION": "encounter_type", "TOTAL_CLAIM_COST": "total_claim_cost",
        "PAYER_COVERAGE": "payer_coverage"})
    e["start_ts"] = pd.to_datetime(e["START"], utc=True)
    e["stop_ts"] = pd.to_datetime(e["STOP"], utc=True)
    e = add_readmission_flags(e, raw["patients"])
    e = e[(e["start_ts"] >= WINDOW_START) & (e["start_ts"] < WINDOW_END)].copy()

    e["los_days"] = ((e["stop_ts"] - e["start_ts"]).dt.total_seconds() / SECONDS_PER_DAY).round(3)
    is_ip = e["encounter_class"] == "inpatient"
    e["is_inpatient"] = is_ip.astype(int)
    e["los_valid"] = (is_ip & e["los_days"].between(0, MAX_PLAUSIBLE_LOS_DAYS)).astype(int)
    e["patient_cost"] = (e["total_claim_cost"] - e["payer_coverage"]).round(2)
    e["date_key"] = e["start_ts"].dt.strftime("%Y%m%d").astype(int)
    cols = ["encounter_id", "patient_id", "organization_id", "payer_id", "date_key",
            "start_ts", "stop_ts", "encounter_class", "snomed_code", "encounter_type",
            "is_inpatient", "los_days", "los_valid", "readmit_eligible", "readmit_30d",
            "total_claim_cost", "payer_coverage", "patient_cost"]
    return e[cols].sort_values("start_ts").reset_index(drop=True)


def build_fact_conditions(raw: dict[str, pd.DataFrame], fact: pd.DataFrame) -> pd.DataFrame:
    """Conditions (SNOMED CT) recorded at encounters inside the window."""
    c = raw["conditions"].rename(columns={"ENCOUNTER": "encounter_id", "PATIENT": "patient_id",
                                          "CODE": "snomed_code", "DESCRIPTION": "condition"})
    c = c.merge(fact[["encounter_id", "date_key", "encounter_class"]], on="encounter_id")
    return c[["encounter_id", "patient_id", "date_key", "encounter_class", "snomed_code",
              "condition"]]


def build_dim_patient(raw: dict[str, pd.DataFrame], fact: pd.DataFrame) -> pd.DataFrame:
    """Patients seen in the window, minus direct identifiers (de-identification habit)."""
    p = raw["patients"][raw["patients"]["Id"].isin(fact["patient_id"])].copy()
    birth = pd.to_datetime(p["BIRTHDATE"])
    death = pd.to_datetime(p["DEATHDATE"])
    as_of = death.where(death < AGE_REFERENCE_DATE, AGE_REFERENCE_DATE)
    age = ((as_of - birth).dt.days / 365.25).astype(int)
    return pd.DataFrame({
        "patient_id": p["Id"], "gender": p["GENDER"], "race": p["RACE"],
        "ethnicity": p["ETHNICITY"], "birth_year": birth.dt.year,
        "deceased": death.notna().astype(int), "age_at_2019_end_or_death": age,
        "age_band": pd.cut(age, AGE_BINS, right=False, labels=AGE_LABELS),
        "county": p["COUNTY"],
    })


def build_dim_date() -> pd.DataFrame:
    """Continuous date dimension for the window (Power BI 'Mark as date table')."""
    days = pd.date_range(WINDOW_START.tz_localize(None), WINDOW_END.tz_localize(None),
                         inclusive="left", freq="D")
    return pd.DataFrame({
        "date_key": days.strftime("%Y%m%d").astype(int), "date": days.date,
        "year": days.year, "quarter": "Q" + days.quarter.astype(str), "month": days.month,
        "month_name": days.strftime("%b"), "year_month": days.strftime("%Y-%m"),
    })


def build_dims(raw: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Payer and organization dimensions (synthetic reference data)."""
    payer = raw["payers"][["Id", "NAME"]].rename(columns={"Id": "payer_id", "NAME": "payer_name"})
    payer["payer_type"] = np.select(
        [payer["payer_name"].isin(["Medicare", "Medicaid", "Dual Eligible"]),
         payer["payer_name"] == "NO_INSURANCE"], ["Public", "Uninsured"], "Private")
    org = raw["organizations"][["Id", "NAME", "CITY", "STATE", "ZIP"]].rename(columns={
        "Id": "organization_id", "NAME": "organization_name", "CITY": "city",
        "STATE": "state", "ZIP": "zip"})
    return payer, org


def integrity_report(fact: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Orphan-key and plausibility checks on the finished star schema."""
    checks = {
        "fact rows": len(fact),
        "duplicate encounter_id": int(fact["encounter_id"].duplicated().sum()),
        "orphan patient_id": int((~fact["patient_id"].isin(dims["dim_patient"]["patient_id"])).sum()),
        "orphan payer_id": int((~fact["payer_id"].isin(dims["dim_payer"]["payer_id"])).sum()),
        "orphan organization_id": int((~fact["organization_id"].isin(
            dims["dim_organization"]["organization_id"])).sum()),
        "orphan date_key": int((~fact["date_key"].isin(dims["dim_date"]["date_key"])).sum()),
        "stop before start": int((fact["stop_ts"] < fact["start_ts"]).sum()),
        f"inpatient stays > {MAX_PLAUSIBLE_LOS_DAYS} days (excluded from ALOS)":
            int(((fact["is_inpatient"] == 1) & (fact["los_valid"] == 0)).sum()),
        "distinct total_claim_cost values": fact["total_claim_cost"].nunique(),
        "share of encounters with cost = 129.16": round(float((fact["total_claim_cost"] == 129.16).mean()), 4),
    }
    return pd.DataFrame({"check": checks.keys(), "value": checks.values()})


def build_all() -> dict[str, pd.DataFrame]:
    """Build every table, write CSVs, and return them."""
    raw = load_raw()
    fact = build_fact_encounters(raw)
    payer, org = build_dims(raw)
    tables = {
        "fact_encounters": fact,
        "fact_conditions": build_fact_conditions(raw, fact),
        "dim_patient": build_dim_patient(raw, fact),
        "dim_date": build_dim_date(),
        "dim_payer": payer,
        "dim_organization": org,
    }
    STAR_DIR.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(STAR_DIR / f"{name}.csv", index=False)
    tables["_integrity"] = integrity_report(fact, tables)
    return tables


if __name__ == "__main__":
    built = build_all()
    for name, t in built.items():
        print(f"{name:18s} {len(t):>7,} rows")
    print(built["_integrity"].to_string(index=False))
