# Capacity model (separate dataset, labelled)

Exact census accounting on a 100,000-admission dataset: admissions minus discharges, day by day.
Modelled occupancy 60.2%; High+Critical acuity = 74% of cost. Occupancy is a model output,
labelled modelled wherever it appears. `prepare_data.py` builds the census tables;
`build_dashboard.py` renders the capacity dashboard; `summary.json` records the headline outputs.
