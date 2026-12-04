# Wattwise Energy Consumption Prediction System

Wattwise is a local web application for exploring household electricity
readings. It cleans a sample CSV, replays its readings in a dashboard, shows
energy and estimated costs, and uses a Linear Regression model to forecast the
next reading.

> **This is a demo, not a live meter.** “Simulated Real-Time Monitoring” means
> that the application reveals readings from the included sample dataset over
> time. It does not connect to a household, smart meter, or external service.

## Application screenshot

The supplied screenshot is included in the repository as
[`dashboard.png`](dashboard.png).

![Wattwise energy application welcome page](dashboard.png)

## What the application does

- **Replays sample readings:** the dashboard advances through the cleaned CSV
  at a configurable interval (5 seconds by default).
- **Summarizes energy use:** it shows the current sample's power, energy used
  so far on the simulated day, sample-period totals, and estimated costs.
- **Visualizes patterns:** custom charts show hourly and daily energy and
  compare actual readings with predictions from held-out test data.
- **Forecasts the next interval:** a trained Linear Regression model estimates
  future active power from the time and previously observed readings.
- **Keeps a reading history:** the history page lists the most recent sample
  readings, newest first.
- **Uses local files:** input, cleaned readings, predictions, and the saved
  model are local files. The app does not require a database or a third-party
  charting service.

## Dashboard pages

| Page | URL | What it shows |
| --- | --- | --- |
| Welcome | `/` | Project introduction and links to the dashboard and analytics. |
| Overview | `/dashboard` | Current simulated power, today's energy and estimated cost, next-hour forecast, hourly/daily charts, total sample-period cost, and recent readings. |
| Analytics | `/analytics` | Hourly and daily energy charts, model MAE/RMSE and test count, and a chart comparing actual and predicted power on later, held-out readings. |
| Reading history | `/history` | Up to 1,000 timestamped sample readings, including active/reactive power, voltage, current, energy, and three sub-meter readings. |

## Units and estimates

- **Power (kW)** is the rate of electricity use at a reading.
- **Energy (kWh)** is power accumulated over a time interval. The sample
  readings are hourly; for an hourly interval, 1 kW corresponds to 1 kWh.
- **Estimated cost** is calculated as `energy in kWh × electricity rate`.
  The default rate is **₹8.00 per kWh** and can be changed in `config.py`.
- The app calculates the interval from the median positive difference between
  timestamps, so the energy estimate follows the sample's actual cadence.
- Costs are estimates based on the configured flat rate. They do not include
  taxes, tiered tariffs, or other charges.

## How the application works

1. `run.py` reads `dataset/energy_consumption.csv`.
2. The preprocessing module checks the required columns, parses and sorts
   timestamps, drops invalid timestamps and duplicate timestamps, converts
   measurements to numeric values, and fills missing numeric values by
   interpolation and forward/back filling. It writes the result to
   `data_processed/cleaned_energy_data.csv` without changing the source CSV.
3. The training module builds features from the cleaned readings, trains and
   evaluates a Linear Regression model using an earlier/later chronological
   split, then saves the model to `models/energy_model.pkl`.
4. Flask serves the pages and JSON API. The simulated monitor starts at the
   24th reading (or the final available reading if fewer are available) and
   moves forward one reading every `SIMULATION_INTERVAL_SECONDS`. At the end
   of the replay, it starts again from that point.
5. The browser requests the JSON API, updates the page, and draws charts using
   the HTML Canvas API and plain JavaScript.
6. Forecast requests use the latest observed readings. The forecast and its
   target timestamp are saved to
   `data_processed/prediction_history.csv`; repeated forecasts for the same
   target timestamp replace the prior row.

## Prediction model

The model predicts `Global_active_power` (kW). For each training example it
uses the following features:

| Feature | Meaning |
| --- | --- |
| `hour` | Hour of the target reading (0–23). |
| `day` | Day of the month. |
| `day_of_week` | Day of the week, with Monday represented as 0. |
| `month` | Month of the year. |
| `lag_1` | Active power at the immediately preceding reading. |
| `lag_2` | Active power two readings earlier. |
| `lag_24` | Active power 24 readings earlier. |
| `rolling_mean_3` | Mean active power of the three preceding readings. |

Only past readings are used for lag and rolling features, avoiding use of the
target's value as an input. Feature rows without enough history are excluded.
The available feature rows are split in time order: the first 80% train the
model and the later 20% are used for evaluation. This is not a random split.

- **MAE (mean absolute error)** reports the average absolute test error in kW.
- **RMSE (root mean squared error)** reports the square-rooted mean squared
  test error in kW, giving larger errors more influence.
- The analytics comparison chart uses up to the latest 72 chronological
  held-out test predictions. It is an evaluation view, not a live forecast
  history chart.
- Forecasting requires at least 24 observed readings. The predicted power is
  clamped to zero or above; predicted energy and cost are calculated from that
  power, the sample interval, and configured electricity rate.

These metrics and forecasts describe this sample dataset and simple model;
they should not be treated as a guarantee of real household consumption.

## Data files

The application expects `dataset/energy_consumption.csv` with these columns:

| Column | Description |
| --- | --- |
| `Date`, `Time` | Reading date and time. |
| `Voltage` | Voltage reading, shown in volts (V). |
| `Global_active_power` | Active power, used for energy calculations and forecasting (kW). |
| `Global_reactive_power` | Reactive power reading, shown in kVAR. |
| `Global_intensity` | Current reading, shown in amperes (A). |
| `Sub_metering_1`, `Sub_metering_2`, `Sub_metering_3` | Additional sub-meter readings retained from the input dataset and displayed in history. |

The source file is required. If it is missing, the application reports an
error rather than silently creating replacement data. The optional
`dataset/household_power_consumption.txt` file is not used by the app's current
data-loading flow.

## Project structure

```text
.
├── backend/
│   ├── app.py                    # Flask pages, JSON APIs, and replay state
│   ├── data_preprocessing.py     # Validate and clean the source CSV
│   ├── energy_analysis.py        # Energy interval, hourly, and daily calculations
│   ├── prediction.py             # Load model, forecast, and record forecasts
│   └── train_model.py             # Features, chronological training, and evaluation
├── config.py                      # Paths, electricity rate, currency, replay interval
├── dashboard.png                  # Application welcome-page screenshot
├── database/                      # Empty placeholder; no database is used
├── data_processed/
│   ├── cleaned_energy_data.csv   # Generated cleaned readings
│   └── prediction_history.csv   # Generated forecast records
├── dataset/
│   ├── energy_consumption.csv    # Required source sample data
│   └── household_power_consumption.txt # Not used by the current application
├── frontend/
│   ├── static/
│   │   ├── css/                  # Base, dashboard, and responsive styles
│   │   └── js/                   # Page behavior, API updates, and Canvas charts
│   └── templates/                # Jinja templates for all four pages
├── models/
│   └── energy_model.pkl          # Generated trained model
├── notebooks/                     # Reserved for notebooks; currently empty
├── tests/
│   ├── test_app.py               # Page and API tests
│   └── test_prediction.py        # Cleaning, feature, model, and history tests
├── requirements.txt               # Python dependencies
└── run.py                         # Prepare data/model and start the web app
```

Generated cleaned data, prediction history, and model files are ignored by
Git. They are regenerated or updated locally as the app runs.

### Frontend files

- `frontend/templates/base.html` provides the shared page shell and navigation.
- `index.html`, `dashboard.html`, `analytics.html`, and `history.html` define
  the page-specific content.
- `frontend/static/css/style.css`, `dashboard.css`, and `responsive.css`
  provide the shared theme, dashboard components, and smaller-screen layout.
- `frontend/static/js/script.js` contains shared browser helpers and navigation
  behavior.
- `dashboard.js` loads summaries, readings, history, and chart data from the
  API.
- `prediction.js` loads the next-interval forecast and displays model metrics.
- `charts.js` draws the bar and comparison charts on native HTML Canvas.

## Technology and dependencies

- **Python** runs data cleaning, analysis, model training, and the web server.
- **Flask** serves pages and JSON endpoints.
- **pandas** reads, cleans, transforms, and aggregates timestamped readings.
- **scikit-learn** provides Linear Regression and the MAE/RMSE evaluation
  functions.
- **NumPy** supports numeric calculations, including RMSE.
- **joblib** saves and loads the trained model bundle.
- **HTML, CSS, Jinja templates, and vanilla JavaScript** build the web UI.
- **HTML Canvas** draws charts without Chart.js or another chart library.

Install the bounded version ranges from `requirements.txt`; the project
does not require a separate database server, Node.js, or frontend package
manager.

The `database/` directory and `backend/database.py` are placeholders only;
the current application does not read or write a database.

## Setup and run on Windows

Open PowerShell in the project folder
(`E:\College\SEM_1\python_proejct`) and run:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run.py
```

If PowerShell prevents virtual-environment activation, use the environment's
interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

When the server starts, open <http://127.0.0.1:5000> in a browser. Stop it
with `Ctrl+C` in the PowerShell window. `run.py` prepares the cleaned CSV and
trains/saves the model before starting Flask in debug mode.

## Configuration

Edit `config.py` to change:

| Setting | Default | Purpose |
| --- | --- | --- |
| `ELECTRICITY_RATE` | `8.0` | Estimated price per kWh. |
| `CURRENCY_SYMBOL` | `₹` | Currency shown for estimated costs. |
| `SIMULATION_INTERVAL_SECONDS` | `5` | Seconds between replayed readings. |

The same file defines paths for the source CSV, generated cleaned CSV,
prediction history, and model. These paths are based on the project directory.

## JSON API

All endpoints are local **GET** requests. Successful responses are JSON.

| Endpoint | Purpose |
| --- | --- |
| `/api/current` | Current simulated sample reading, monitoring mode, and seconds until the next update. |
| `/api/today` | Energy and estimated cost accumulated through the current simulated time, plus average power and reading count. |
| `/api/hourly` | Hourly energy totals for the current simulated date. |
| `/api/daily` | Daily energy, average power, reading count, and estimated cost across the sample. |
| `/api/history?limit=100` | Most recent readings, newest first. `limit` must be between 1 and 1,000; defaults to 100. |
| `/api/prediction/next-hour` | Forecast power and energy for the next sample interval, estimated cost, and model metrics. |
| `/api/cost` | Current simulated day's, full sample-period's, and next-interval's estimated costs. |
| `/api/actual-vs-predicted` | Chronological held-out test predictions, actual values, and model metrics. |
| `/api/summary` | Dashboard summary values, dataset range, and model metrics. |
| `/api/health` | Basic app status, dataset paths/availability, and monitoring mode. |

Invalid history limits return a JSON error with HTTP 422. Missing required
files return an explicit error (HTTP 503); other invalid input and server/file
errors are also reported as JSON.

## Tests

With dependencies installed and the source dataset present, run the tests from
the project folder:

```powershell
python -m unittest discover -s tests -v
```

The tests cover page rendering, API response shapes, invalid history limits,
unknown routes, data cleaning, chronological model training, forecast feature
construction, and prediction-history deduplication.

## Troubleshooting

- **Missing sample dataset:** ensure `dataset/energy_consumption.csv` exists
  and has the required columns listed above.
- **Missing Python packages:** activate `.venv` and run
  `python -m pip install -r requirements.txt`.
- **Model or cleaned data looks stale:** run `python run.py` again; it rebuilds
  cleaned data from a newer source CSV and trains/saves the model at startup.
- **PowerShell activation is blocked:** use the `.venv\Scripts\python.exe`
  commands in the setup section instead of activating the environment.
- **Port 5000 is already in use:** stop the other local process using that
  port before starting this app.
