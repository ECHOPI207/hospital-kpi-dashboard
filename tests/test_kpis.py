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
