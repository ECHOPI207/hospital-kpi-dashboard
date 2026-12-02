"""One command: build the star schema, compute every KPI, write reports/.

Usage (from the project folder):  python src/run_all.py
Then launch the dashboard:         streamlit run app/dashboard.py
"""

from __future__ import annotations

import json

import pandas as pd

import build_star_schema
import kpis
from config import REPORTS_DIR, TABLES_DIR


def save(table: pd.DataFrame, name: str) -> None:
    """Write a CSV to reports/tables."""
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(TABLES_DIR / name, index=False)


def to_builtin(d: dict) -> dict:
    """Round floats and cast numpy scalars so the dict is JSON-serialisable."""
    return {k: (round(float(v), 4) if isinstance(v, float) or hasattr(v, "dtype") else v)
            for k, v in d.items()}


def main() -> None:
    """Build, compute and save every KPI table plus a headline JSON."""
    built = build_star_schema.build_all()
    save(built["_integrity"], "00_star_schema_integrity.csv")

    t = kpis.load_star()
    fact = t["fact"]
    save(kpis.yearly_kpis(fact).round(4), "01_kpis_by_year.csv")
    save(kpis.encounters_by_class_month(fact), "02_encounters_by_class_month.csv")
    save(fact.groupby("encounter_class").size().rename("encounters").reset_index()
         .sort_values("encounters", ascending=False), "02_encounters_by_class.csv")
    save(kpis.payer_mix(fact).round(4), "03_payer_mix.csv")
    save(kpis.top_conditions(t["fact_conditions"], fact), "04_top10_conditions.csv")
    save(kpis.demographics(t["dim_patient"], fact), "05_demographics.csv")

    headline = {
        "window": "2010-01-01 to 2019-12-31",
        "encounters": len(fact), "patients": int(fact["patient_id"].nunique()),
        "organizations_used": int(fact["organization_id"].nunique()),
        **kpis.alos(fact), **kpis.readmission_rate(fact),
        **kpis.ed_visits_per_1000(fact), **kpis.finance(fact),
    }
    headline = to_builtin(headline)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "kpi_results.json").write_text(json.dumps(headline, indent=2))
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
