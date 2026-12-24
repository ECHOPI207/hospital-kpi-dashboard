"""Tests for KPI definitions and star-schema integrity."""
from pathlib import Path
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]

def test_kpi_definitions_documented():
    md = (ROOT / "KPI_DEFINITIONS.md").read_text().lower()
    for kpi in ["length of stay", "ed", "coverage", "readmission"]:
        assert kpi in md

def test_star_schema_integrity():
    integ = pd.read_csv(ROOT / "reports/tables/00_star_schema_integrity.csv")
    nums = integ.select_dtypes("number")
    assert nums.size == 0 or (nums.fillna(0) >= 0).all().all()

def test_kpi_engine_single_source():
    assert (ROOT / "src/kpis.py").exists()

def test_dashboard_app_exists():
    assert (ROOT / "app/dashboard.py").exists()

def test_synthetic_labelled():
    text = (ROOT / "KPI_DEFINITIONS.md").read_text().lower()
    assert "synthetic" in text or "synthea" in text

def test_capacity_layer_separate():
    assert (ROOT / "capacity_model").exists()

def test_capacity_outputs():
    import json
    s = json.loads((ROOT / "capacity_model/summary.json").read_text())
    assert s  # headline outputs recorded

def test_capacity_labelled_modelled():
    readme = (ROOT / "capacity_model/README.md").read_text().lower()
    assert "modelled" in readme

def test_powerbi_measures_present():
    assert (ROOT / "powerbi/measures.dax").exists()


# --- Data characterisation -------------------------------------------------
# These pin the facts the README states about what Synthea generated, so the
# claims and the data cannot drift apart.

def _fact():
    return pd.read_csv(ROOT / "data/processed/star_schema/fact_encounters.csv")


def test_inpatient_stays_are_about_one_day():
    """ALOS 1.05 d is Synthea's one-day encounters, not a hospital ALOS."""
    los = _fact().query("los_valid == 1")["los_days"]
    assert los.min() == pytest.approx(1.0)
    assert los.median() == pytest.approx(1.016)
    assert (los <= 1.1).mean() > 0.87


def test_claim_cost_takes_two_values():
    """Money KPIs are a near-constant times a count."""
    costs = _fact()["total_claim_cost"]
    assert costs.nunique() == 2
    assert sorted(costs.unique()) == pytest.approx([77.49, 129.16])


def test_readmissions_come_from_eighteen_patients():
    """The top-5 concentration figure has a base of 18 patients."""
    ip = _fact().query("is_inpatient == 1")
    per_patient = ip.groupby("patient_id")["readmit_30d"].sum()
    assert int((per_patient > 0).sum()) == 18
    assert int(per_patient.max()) == 48


def test_capacity_case_mix_index_is_the_severity_scale():
    """`case_mix_index` is mean SEVERITY_WEIGHT, not a DRG-weighted CMI."""
    sev = pd.read_csv(ROOT / "capacity_model/tables/kpi_by_severity.csv")
    sev = sev.set_index("Severity_Level")["case_mix_index"]
    assert sev["Low"] == pytest.approx(1.0)
    assert sev["Medium"] == pytest.approx(2.0)
    assert sev["High"] == pytest.approx(3.0)
    assert sev["Critical"] == pytest.approx(4.0)


def test_capacity_departments_are_one_population():
    dept = pd.read_csv(ROOT / "capacity_model/tables/kpi_by_department.csv")
    assert len(dept) == 10
    assert dept["alos"].max() - dept["alos"].min() < 0.3
    assert dept["readmit_pct"].max() - dept["readmit_pct"].min() < 1.0


def test_characterisation_output_matches_the_readme():
    import json
    path = ROOT / "reports/data_characterisation.json"
    assert path.exists(), "run python src/characterise_data.py"
    d = json.loads(path.read_text())
    assert d["distinct_total_claim_cost_values"] == 2
    assert d["patients_with_any_readmission"] == 18
    assert d["capacity_layer"]["readmit_pct_by_severity"]["Low"] == pytest.approx(0.0)
