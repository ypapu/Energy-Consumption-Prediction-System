"""Flask application and JSON APIs for the simulated energy dashboard."""

import logging
import threading
import time

import pandas as pd
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from config import (
    BASE_DIR,
    CLEAN_DATA_PATH,
    CURRENCY_SYMBOL,
    ELECTRICITY_RATE,
    MODEL_PATH,
    SAMPLE_DATA_PATH,
    SIMULATION_INTERVAL_SECONDS,
)
from backend.data_preprocessing import load_cleaned_data
from backend.energy_analysis import add_energy_column, daily_energy, hourly_energy
from backend.prediction import comparison_data, load_model, predict_next_hour
from backend.train_model import train_and_save_model


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_STATE_LOCK = threading.Lock()
_DATA: pd.DataFrame | None = None
_DATA_SIGNATURE: tuple[float | None, float | None] | None = None
_MODEL_BUNDLE: dict | None = None
_MODEL_MTIME: float | None = None
_MONITOR_STARTED_AT: float | None = None
_MONITOR_START_INDEX = 0


def _file_mtime(path) -> float | None:
    return path.stat().st_mtime if path.is_file() else None


def get_data() -> pd.DataFrame:
    """Load cleaned CSV data and refresh the in-memory copy if its files change."""
    global _DATA, _DATA_SIGNATURE, _MONITOR_STARTED_AT
    with _STATE_LOCK:
        signature = (_file_mtime(CLEAN_DATA_PATH), _file_mtime(SAMPLE_DATA_PATH))
        if _DATA is None or signature != _DATA_SIGNATURE:
            _DATA = load_cleaned_data()
            _DATA_SIGNATURE = (_file_mtime(CLEAN_DATA_PATH), _file_mtime(SAMPLE_DATA_PATH))
            _MONITOR_STARTED_AT = None
        return _DATA


def get_model_bundle() -> dict:
    """Load the saved model, training and saving it from real cleaned data if absent."""
    global _MODEL_BUNDLE, _MODEL_MTIME
    model_mtime = _file_mtime(MODEL_PATH)
    if _MODEL_BUNDLE is not None and model_mtime == _MODEL_MTIME:
        return _MODEL_BUNDLE
    if model_mtime is None:
        _MODEL_BUNDLE = train_and_save_model(get_data(), MODEL_PATH)
        _MODEL_MTIME = _file_mtime(MODEL_PATH)
        return _MODEL_BUNDLE
    _MODEL_BUNDLE = load_model(MODEL_PATH)
    _MODEL_MTIME = model_mtime
    return _MODEL_BUNDLE


def _monitor_position() -> tuple[pd.DataFrame, int]:
    global _MONITOR_STARTED_AT, _MONITOR_START_INDEX
    data = get_data()
    with _STATE_LOCK:
        if _MONITOR_STARTED_AT is None:
            _MONITOR_START_INDEX = min(23, len(data) - 1)
            _MONITOR_STARTED_AT = time.monotonic()
        elapsed_steps = int(
            (time.monotonic() - _MONITOR_STARTED_AT) / SIMULATION_INTERVAL_SECONDS
        )
        replay_length = len(data) - _MONITOR_START_INDEX
        index = _MONITOR_START_INDEX + elapsed_steps % replay_length
        return data, index


def _prediction_data() -> pd.DataFrame:
    data, index = _monitor_position()
    observed = data.iloc[: index + 1]
    if len(observed) < 24:
        raise ValueError("At least 24 simulated readings are required for a forecast.")
    return observed


def _row_dict(row: pd.Series) -> dict:
    """Convert a CSV reading to JSON-safe values with explicit power and energy units."""
    return {
        "timestamp": pd.Timestamp(row["Timestamp"]).isoformat(timespec="seconds"),
        "date": str(row["Date"]),
        "time": str(row["Time"]),
        "voltage_v": float(row["Voltage"]),
        "power_kw": float(row["Global_active_power"]),
        "reactive_power_kvar": float(row["Global_reactive_power"]),
        "current_a": float(row["Global_intensity"]),
        "sub_metering_1": float(row["Sub_metering_1"]),
        "sub_metering_2": float(row["Sub_metering_2"]),
        "sub_metering_3": float(row["Sub_metering_3"]),
    }


def _active_day_rows(through_current_time: bool = False) -> tuple[pd.DataFrame, pd.Series]:
    data, index = _monitor_position()
    current_row = data.iloc[index]
    same_day = data[
        pd.to_datetime(data["Timestamp"]).dt.date
        == pd.Timestamp(current_row["Timestamp"]).date()
    ]
    if through_current_time:
        same_day = same_day[same_day["Timestamp"] <= current_row["Timestamp"]]
    return same_day, current_row


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "frontend" / "templates"),
        static_folder=str(BASE_DIR / "frontend" / "static"),
    )

    @app.errorhandler(FileNotFoundError)
    def handle_missing_file(error: FileNotFoundError):
        logger.error("%s", error)
        return jsonify({"error": str(error)}), 503

    @app.errorhandler(ValueError)
    def handle_invalid_data(error: ValueError):
        logger.error("%s", error)
        return jsonify({"error": str(error)}), 422

    @app.errorhandler(OSError)
    def handle_file_error(error: OSError):
        logger.exception("A required project file could not be accessed.")
        return jsonify({"error": str(error)}), 500

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        return jsonify({"error": error.description}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        logger.exception("Unexpected application error.")
        return jsonify({"error": "An unexpected server error occurred."}), 500

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/dashboard")
    def dashboard():
        return render_template("dashboard.html")

    @app.get("/analytics")
    def analytics():
        return render_template("analytics.html")

    @app.get("/history")
    def history():
        return render_template("history.html")

    @app.get("/api/current")
    def current_reading():
        data, index = _monitor_position()
        return jsonify(
            {
                "reading": _row_dict(data.iloc[index]),
                "monitoring_mode": "Simulated Real-Time Monitoring",
                "next_update_seconds": SIMULATION_INTERVAL_SECONDS,
            }
        )

    @app.get("/api/today")
    def today_consumption():
        readings, current_row = _active_day_rows(through_current_time=True)
        interval = add_energy_column(readings)
        energy_kwh = float(interval["Energy_kWh"].sum())
        return jsonify(
            {
                "date": pd.Timestamp(current_row["Timestamp"]).strftime("%Y-%m-%d"),
                "energy_kwh": energy_kwh,
                "estimated_cost": energy_kwh * ELECTRICITY_RATE,
                "average_power_kw": float(readings["Global_active_power"].mean()),
                "reading_count": int(len(readings)),
                "electricity_rate": ELECTRICITY_RATE,
                "currency_symbol": CURRENCY_SYMBOL,
            }
        )

    @app.get("/api/hourly")
    def hourly_consumption():
        readings, current_row = _active_day_rows(through_current_time=True)
        return jsonify(
            {
                "date": pd.Timestamp(current_row["Timestamp"]).strftime("%Y-%m-%d"),
                "unit": "kWh",
                "readings": hourly_energy(readings).to_dict(orient="records"),
            }
        )

    @app.get("/api/daily")
    def daily_consumption():
        data = get_data()
        daily = daily_energy(data)
        daily["estimated_cost"] = daily["energy_kwh"] * ELECTRICITY_RATE
        return jsonify({"unit": "kWh", "readings": daily.to_dict(orient="records")})

    @app.get("/api/history")
    def historical_readings():
        data = get_data()
        try:
            limit = int(request.args.get("limit", "100"))
        except ValueError as error:
            raise ValueError("The history limit must be a whole number.") from error
        if limit < 1 or limit > 1000:
            raise ValueError("The history limit must be between 1 and 1000.")
        readings = add_energy_column(data).tail(limit).iloc[::-1]
        return jsonify(
            {
                "count": int(len(readings)),
                "readings": [
                    {**_row_dict(row), "energy_kwh": float(row["Energy_kWh"])}
                    for _, row in readings.iterrows()
                ],
            }
        )

    @app.get("/api/prediction/next-hour")
    def next_hour_prediction():
        return jsonify(predict_next_hour(_prediction_data(), get_model_bundle()))

    @app.get("/api/cost")
    def estimated_cost():
        today = today_consumption().get_json()
        daily = daily_energy(get_data())
        total_energy = float(daily["energy_kwh"].sum())
        prediction = predict_next_hour(_prediction_data(), get_model_bundle())
        return jsonify(
            {
                "date": today["date"],
                "daily_cost": today["estimated_cost"],
                "total_cost": total_energy * ELECTRICITY_RATE,
                "predicted_cost": prediction["estimated_cost"],
                "electricity_rate": ELECTRICITY_RATE,
                "currency_symbol": CURRENCY_SYMBOL,
                "unit": "estimated",
            }
        )

    @app.get("/api/actual-vs-predicted")
    def actual_vs_predicted():
        data = get_data()
        bundle = get_model_bundle()
        return jsonify(
            {
                "unit": "kW",
                "metrics": bundle["metrics"],
                "readings": comparison_data(bundle, data),
            }
        )

    @app.get("/api/summary")
    def dashboard_summary():
        data, index = _monitor_position()
        latest = data.iloc[index]
        today, _ = _active_day_rows(through_current_time=True)
        today_energy = float(add_energy_column(today)["Energy_kWh"].sum())
        all_days = daily_energy(data)
        total_energy = float(all_days["energy_kwh"].sum())
        bundle = get_model_bundle()
        return jsonify(
            {
                "latest_reading": _row_dict(latest),
                "today_energy_kwh": today_energy,
                "today_estimated_cost": today_energy * ELECTRICITY_RATE,
                "total_energy_kwh": total_energy,
                "total_estimated_cost": total_energy * ELECTRICITY_RATE,
                "average_power_kw": float(data["Global_active_power"].mean()),
                "electricity_rate": ELECTRICITY_RATE,
                "currency_symbol": CURRENCY_SYMBOL,
                "dataset_readings": int(len(data)),
                "dataset_start": pd.Timestamp(data.iloc[0]["Timestamp"]).isoformat(
                    timespec="seconds"
                ),
                "dataset_end": pd.Timestamp(data.iloc[-1]["Timestamp"]).isoformat(
                    timespec="seconds"
                ),
                "model_metrics": bundle["metrics"],
            }
        )

    @app.get("/api/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "dataset": str(SAMPLE_DATA_PATH),
                "cleaned_dataset": str(CLEAN_DATA_PATH),
                "dataset_available": SAMPLE_DATA_PATH.is_file()
                or CLEAN_DATA_PATH.is_file(),
                "monitoring_mode": "Simulated Real-Time Monitoring",
            }
        )

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
