# Real-Time Energy Consumption & Prediction System

A local Flask dashboard that replays a **30-day sample dataset** as
**Simulated Real-Time Monitoring**. It is not connected to a physical meter.
All readings and prediction history are stored as CSV files; this project does
not use a database or a third-party charting library.

## What the units mean

- **Power (kW)** is the rate at which electricity is being used at a reading.
- **Energy (kWh)** is power accumulated over time. For this hourly sample, one
  reading represents one hour, so a reading of 1 kW corresponds to 1 kWh.
- Cost is an estimate: energy in kWh multiplied by the adjustable
  `ELECTRICITY_RATE` in `config.py` (default: ₹8.00 per kWh).

## Run in Windows PowerShell

Open PowerShell in this project folder (`E:\College\SEM_1\python_proejct`) and
run:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run.py
```

If PowerShell blocks activation, use the venv interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

Open <http://127.0.0.1:5000>. To stop the local server, press `Ctrl+C`.
`run.py` cleans the existing sample CSV and trains/saves the Linear Regression
model before starting Flask.

The sample input is `dataset/energy_consumption.csv`; the app intentionally
does not manufacture replacement readings if this file is missing. Restore the
sample CSV and run again to resolve the displayed missing-file error.

## Project files

- `config.py` contains project paths, the configurable electricity rate,
  currency symbol, and replay update interval.
- `dataset/energy_consumption.csv` is the generated, local demo dataset.
- `backend/data_preprocessing.py` validates columns, parses dates, fills
  missing/invalid numeric readings, removes duplicate timestamps, and writes
  `data_processed/cleaned_energy_data.csv`. It never changes the source CSV.
- `backend/train_model.py` builds time and historical lag features, splits the
  series chronologically, trains Linear Regression, evaluates MAE/RMSE, and
  saves `models/energy_model.pkl`.
- `backend/prediction.py` predicts from the latest observed readings and stores
  forecasts in `data_processed/prediction_history.csv`, deduplicated by target
  timestamp.
- `backend/energy_analysis.py` aggregates estimated kWh and cost.
- `backend/app.py` serves the HTML pages and CSV-backed JSON APIs.
- `frontend/templates/` holds the landing, dashboard, analytics, and history
  pages. `frontend/static/css/` contains the responsive styles, and
  `frontend/static/js/` contains page behavior and custom Canvas charts.
- `run.py` prepares data and the model, then starts the local Flask server.

## API routes

All endpoints are GET requests:

| Route | Purpose |
| --- | --- |
| `/api/current` | Advances the simulated reading |
| `/api/today` | Energy and cost through the current simulated time |
| `/api/hourly` | Hourly energy for the current simulated date |
| `/api/daily` | Daily energy and estimated cost for the dataset |
| `/api/history?limit=100` | Most recent readings (limit 1–1000) |
| `/api/prediction/next-hour` | Next-interval power/energy forecast |
| `/api/cost` | Daily, total, and predicted estimated cost |
| `/api/actual-vs-predicted` | Chronological test predictions and MAE/RMSE |
| `/api/summary` | Dashboard summary values |
| `/api/health` | Server and sample-data availability |

Charts are drawn with native HTML Canvas and vanilla JavaScript; no Chart.js or
other charting library is loaded.

## Tests

After installing the requirements, run:

```powershell
python -m unittest discover -s tests -v
```
