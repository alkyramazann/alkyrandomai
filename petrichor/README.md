# Petrichor: Seattle next-day rain odds
Interactive page that turns today's weather into tomorrow's rain probability.

## Run
    pip install pandas scikit-learn
    python backend/build.py      # downloads data, trains, writes frontend/index.html + model.json
    open frontend/index.html     # no server needed

## Data
vega-datasets `seattle-weather.csv` (2012-01-01 to 2015-12-31, 1,461 days), BSD-3-Clause, derived from NOAA records.
https://github.com/vega/vega-datasets

## Method
Logistic regression (standardised features: rain today, high, temperature range, wind, wet-day flag, sin/cos of day of year). Target: next-day label is "rain". Time split: train 2012-2014 (1,096 days), test 2015 (364 days).

## Results (2015 holdout, computed by build.py)
| Metric | Value |
|---|---|
| Accuracy | 71.2% |
| Majority-class baseline | 60.4% |
| "Tomorrow = today" baseline | 70.3% |
| ROC AUC | 0.767 |
| Brier score | 0.194 |
Rain follows a wet day 66.9% of the time vs 26.8% after a dry day.

## Limitations
One city, four years. The model beats the persistence baseline by under one point of accuracy, so its main value is calibrated probabilities, not sharper yes/no calls. Not a substitute for an official forecast.

## Future work
Add humidity and pressure data, longer history, and a FastAPI endpoint for the model.
