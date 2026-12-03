"""Build the P10 star schema and KPI tables from the Kaggle admissions file.

Occupancy note: the source has no bed-capacity field, so capacity is modeled
per department as ceil(peak daily census / 0.85) and stored in an explicit
assumption table. Census itself is computed exactly from admission/discharge
dates; only the capacity denominator is an assumption, and it is labelled
"modeled" everywhere it is used.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
RAW = HERE / "data" / "raw"
CLEAN = HERE / "data" / "clean"
PBI = HERE / "powerbi"
TABLES = HERE / "tables"
for d in (CLEAN, PBI, TABLES):
    d.mkdir(parents=True, exist_ok=True)

SEVERITY_WEIGHT = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}


def main():
    df = pd.read_csv(RAW / "Hospital_Operations_Dataset.csv",
                     parse_dates=["Admission_Date", "Discharge_Date"])
    df["admission_date"] = df["Admission_Date"].dt.normalize()
    df["discharge_date"] = df["Discharge_Date"].dt.normalize()
    df["los_days"] = (df["discharge_date"] - df["admission_date"]).dt.days
    assert (df["los_days"] == df["Length_of_Stay_Days"]).all(), "LOS mismatch"
    df["age_band"] = pd.cut(df["Age"], bins=[-1, 17, 39, 59, 74, 200],
                            labels=["0-17", "18-39", "40-59", "60-74", "75+"])
    df["severity_weight"] = df["Severity_Level"].map(SEVERITY_WEIGHT)
    df["month"] = df["admission_date"].dt.to_period("M").astype(str)

    # Daily census per department (exact from dates; discharge day excluded)
    days = pd.date_range(df["admission_date"].min(), df["discharge_date"].max())
    census_frames = []
    capacity = {}
    for dept, g in df.groupby("Department"):
        adm = g["admission_date"].value_counts().reindex(days, fill_value=0)
        dis = g["discharge_date"].value_counts().reindex(days, fill_value=0)
        cen = adm.cumsum() - dis.cumsum()
        peak = int(cen.max())
        cap = math.ceil(peak / 0.85)
        capacity[dept] = {"peak_census": peak, "modeled_beds": cap}
        census_frames.append(pd.DataFrame(
            {"date": days, "department": dept, "census": cen.values,
             "modeled_beds": cap, "occupancy_pct": (100 * cen / cap).round(1)}))
    census = pd.concat(census_frames, ignore_index=True)
    census.to_csv(CLEAN / "daily_census.csv", index=False)

    # Star schema for Power BI
    dim_date = pd.DataFrame({"date": days})
    dim_date["year"] = dim_date["date"].dt.year
    dim_date["month"] = dim_date["date"].dt.month
    dim_date["month_name"] = dim_date["date"].dt.strftime("%b %Y")
    dim_date["year_month"] = dim_date["date"].dt.strftime("%Y-%m")
    dim_date["day_name"] = dim_date["date"].dt.day_name()
    dim_date["is_weekend"] = (dim_date["date"].dt.dayofweek >= 5).astype(int)
    dim_department = pd.DataFrame(
        [{"department": d, "peak_census": v["peak_census"],
          "modeled_beds": v["modeled_beds"]} for d, v in sorted(capacity.items())])
    fact = df[["Patient_ID", "admission_date", "discharge_date", "Department",
               "Diagnosis", "Severity_Level", "severity_weight", "Age", "age_band",
               "Gender", "los_days", "Wait_Time_Minutes", "Doctor_ID",
               "Insurance_Type", "Treatment_Cost_USD", "Readmission_Flag",
               "Outcome"]].copy()
    fact.columns = ["patient_id", "admission_date", "discharge_date", "department",
                    "diagnosis", "severity", "severity_weight", "age", "age_band",
                    "gender", "los_days", "wait_minutes", "doctor_id", "insurance",
                    "cost_usd", "readmission_flag", "outcome"]
    dim_date.to_csv(PBI / "dim_date.csv", index=False)
    dim_department.to_csv(PBI / "dim_department.csv", index=False)
    census.to_csv(PBI / "fact_daily_census.csv", index=False)
    fact.to_csv(PBI / "fact_admissions.csv", index=False)
    df.to_csv(CLEAN / "admissions_clean.csv.gz", index=False, compression="gzip")

    def kpi(g):
        return pd.Series({
            "admissions": len(g),
            "alos": round(g["los_days"].mean(), 2),
            "median_los": float(g["los_days"].median()),
            "bed_days": int(g["los_days"].sum()),
            "readmit_pct": round(100 * g["Readmission_Flag"].mean(), 2),
            "mortality_pct": round(100 * (g["Outcome"] == "Deceased").mean(), 2),
            "wait_mean_min": round(g["Wait_Time_Minutes"].mean(), 1),
            "wait_median_min": float(g["Wait_Time_Minutes"].median()),
            "cost_mean_usd": round(g["Treatment_Cost_USD"].mean(), 0),
            "cost_total_usd": int(g["Treatment_Cost_USD"].sum()),
            "case_mix_index": round(g["severity_weight"].mean(), 2),
        })

    by_dept = df.groupby("Department").apply(kpi, include_groups=False).reset_index()
    occ = census.groupby("department").agg(
        mean_census=("census", "mean"), mean_occupancy_pct=("occupancy_pct", "mean"),
        peak_occupancy_pct=("occupancy_pct", "max")).round(1).reset_index()
    by_dept = by_dept.merge(dim_department, left_on="Department", right_on="department")
    by_dept = by_dept.merge(occ, on="department").drop(columns=["department"])
    by_dept.to_csv(TABLES / "kpi_by_department.csv", index=False)
    df.groupby("month").apply(kpi, include_groups=False).reset_index().to_csv(
        TABLES / "kpi_by_month.csv", index=False)
    df.groupby("Severity_Level").apply(kpi, include_groups=False).reset_index().to_csv(
        TABLES / "kpi_by_severity.csv", index=False)
    df.groupby("Insurance_Type").apply(kpi, include_groups=False).reset_index().to_csv(
        TABLES / "kpi_by_insurance.csv", index=False)
    df.groupby("age_band", observed=True).apply(kpi, include_groups=False).reset_index().to_csv(
        TABLES / "kpi_by_age_band.csv", index=False)
    census.groupby(census["date"].dt.strftime("%Y-%m")).agg(
        mean_census=("census", "sum")).to_csv(TABLES / "census_monthly_total.csv")

    total = kpi(df)
    summary = {
        "records": int(len(df)), "days": int(len(days)),
        "date_min": str(days.min().date()), "date_max": str(days.max().date()),
        "departments": int(df["Department"].nunique()),
        "doctors": int(df["Doctor_ID"].nunique()),
        "alos": float(total["alos"]), "median_los": float(total["median_los"]),
        "bed_days": int(total["bed_days"]),
        "readmit_pct": float(total["readmit_pct"]),
        "mortality_pct": float(total["mortality_pct"]),
        "wait_mean_min": float(total["wait_mean_min"]),
        "cost_total_usd": int(total["cost_total_usd"]),
        "cost_mean_usd": float(total["cost_mean_usd"]),
        "case_mix_index": float(total["case_mix_index"]),
        "mean_census_total": round(float(census.groupby("date")["census"].sum().mean()), 1),
        "peak_census_total": int(census.groupby("date")["census"].sum().max()),
        "modeled_beds_total": int(dim_department["modeled_beds"].sum()),
        "mean_occupancy_pct": round(float(census["occupancy_pct"].mean()), 1),
        "capacity_assumption": "modeled_beds = ceil(peak daily census / 0.85) per department",
        "license": "Apache 2.0 (Kaggle dataset arsalanjamal002/hospital-operations-dataset)",
        "data_nature": "synthetic (publisher-stated); volumes are near-uniform across departments",
    }
    (HERE / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    print(by_dept[["Department", "admissions", "alos", "readmit_pct",
                   "mean_occupancy_pct", "case_mix_index"]].to_string(index=False))


if __name__ == "__main__":
    main()
