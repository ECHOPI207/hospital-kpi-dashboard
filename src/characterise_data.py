"""Characterise the Synthea export behind the KPIs.

Every number in `reports/kpi_results.json` is computed correctly from the star
schema. This script measures what that star schema actually contains, so the
README can say which KPIs describe a hospital and which describe Synthea's
generator. It reads only committed files and writes
`reports/data_characterisation.json`.

Run: python src/characterise_data.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
STAR = ROOT / "data" / "processed" / "star_schema"
CAPACITY = ROOT / "capacity_model" / "tables"
OUT = ROOT / "reports" / "data_characterisation.json"

NEAR_ONE_DAY = 1.1
TOP_COSTS = 5


def characterise(fact: pd.DataFrame) -> dict:
    """Measure length of stay, claim-cost cardinality and the readmission base."""
    ip = fact[fact["is_inpatient"] == 1]
    los = fact.loc[fact["los_valid"] == 1, "los_days"]
    costs = fact["total_claim_cost"].value_counts()
    per_patient = ip.groupby("patient_id")["readmit_30d"].sum()
    with_readmit = per_patient[per_patient > 0]

    return {
        "encounters": int(len(fact)),
        "inpatient_stays": int(len(ip)),
        # Length of stay
        "los_min_days": float(los.min()),
        "los_median_days": float(los.median()),
        "los_p75_days": float(los.quantile(0.75)),
        "los_share_at_or_below_1_1_days": float((los <= NEAR_ONE_DAY).mean()),
        # Claim cost
        "distinct_total_claim_cost_values": int(fact["total_claim_cost"].nunique()),
        "top_total_claim_cost_values": {
            f"{v:.2f}": int(n) for v, n in costs.head(TOP_COSTS).items()
        },
        # Readmission base
        "inpatient_patients": int(ip["patient_id"].nunique()),
        "patients_with_any_readmission": int(len(with_readmit)),
        "readmissions_30d": int(ip["readmit_30d"].sum()),
        "max_readmissions_for_one_patient": int(per_patient.max()),
    }


def characterise_capacity() -> dict:
    """Measure the capacity layer's committed per-department and per-severity tables.

    `case_mix_index` there is the mean of SEVERITY_WEIGHT, which
    `capacity_model/prepare_data.py` sets to Low 1, Medium 2, High 3, Critical 4.
    That is an average severity on a scale invented in this repository, not a
    case-mix index derived from DRG relative weights, so this records both the
    department spread and the exact per-severity values.
    """
    dept = pd.read_csv(CAPACITY / "kpi_by_department.csv")
    sev = pd.read_csv(CAPACITY / "kpi_by_severity.csv")
    sev = sev.set_index("Severity_Level")

    return {
        "departments": int(len(dept)),
        "alos_spread_days": float(dept["alos"].max() - dept["alos"].min()),
        "readmit_pct_spread": float(dept["readmit_pct"].max() - dept["readmit_pct"].min()),
        "case_mix_index_spread": float(
            dept["case_mix_index"].max() - dept["case_mix_index"].min()
        ),
        "case_mix_index_by_severity": {
            k: float(sev.loc[k, "case_mix_index"]) for k in sev.index
        },
        "alos_by_severity_days": {k: float(sev.loc[k, "alos"]) for k in sev.index},
        "readmit_pct_by_severity": {
            k: float(sev.loc[k, "readmit_pct"]) for k in sev.index
        },
    }


def main() -> None:
    fact = pd.read_csv(STAR / "fact_encounters.csv")
    result = characterise(fact)
    result["capacity_layer"] = characterise_capacity()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
