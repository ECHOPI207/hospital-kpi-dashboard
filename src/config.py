"""Paths, analysis window and documented assumptions for Project 2."""

from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
STAR_DIR = PROJECT_DIR / "data" / "processed" / "star_schema"
REPORTS_DIR = PROJECT_DIR / "reports"
TABLES_DIR = REPORTS_DIR / "tables"

# Analysis window: full calendar years in which Synthea simulates complete
# care histories. Pre-2010 records are sparse back-filled history, and 2020
# stops on 2020-04-28 (partial year).
WINDOW_START = pd.Timestamp("2010-01-01", tz="UTC")
WINDOW_END = pd.Timestamp("2020-01-01", tz="UTC")       # exclusive
DATA_END = pd.Timestamp("2020-04-28", tz="UTC")         # last encounter in file

READMISSION_DAYS = 30
# Acute-care plausibility cap for ALOS: inpatient stays longer than this are
# reported as data-quality exceptions and excluded from ALOS (not deleted).
MAX_PLAUSIBLE_LOS_DAYS = 30

AGE_BINS = [0, 18, 35, 50, 65, 80, 200]
AGE_LABELS = ["0-17", "18-34", "35-49", "50-64", "65-79", "80+"]
AGE_REFERENCE_DATE = pd.Timestamp("2019-12-31")  # age is reported as of window end

SYNTHETIC_FOOTER = ("Synthetic data - Synthea(TM) sample, April 2020 release. "
                    "No real patients. Educational dashboard, not for clinical use.")
