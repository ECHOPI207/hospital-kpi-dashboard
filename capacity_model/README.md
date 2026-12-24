# Capacity model (separate dataset, labelled)

Exact census accounting on a 100,000-admission dataset: admissions minus discharges, day by day.
Modelled occupancy 60.2%; High+Critical acuity = 74% of cost. Occupancy is a model output,
labelled modelled wherever it appears. `prepare_data.py` builds the census tables;
`build_dashboard.py` renders the capacity dashboard; `summary.json` records the headline outputs.

## What `case_mix_index` is here

`prepare_data.py` sets `SEVERITY_WEIGHT = {"Low": 1, "Medium": 2, "High": 3,
"Critical": 4}` and `case_mix_index` is the mean of that weight. It is therefore
an average severity level on a scale invented in this repository, not a case-mix
index derived from DRG relative weights, where 1.0 is the average case and a
hospital's figure is comparable across hospitals. The 1.88-1.92 range across
departments should be read as "average severity sits just below Medium-High",
nothing more.

The source file fixes length of stay, cost and readmission by severity (2.0 /
4.5 / 9.96 / 19.94 days; 551 / 3,008 / 9,997 / 32,646 USD; 0% / 0% / 30.2% /
28.7%), and its ten departments differ by 0.21 days of ALOS and 0.95 points of
readmission. The census accounting and queueing model are exact; the file has no
between-department difference for them to surface.
