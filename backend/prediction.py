"""Next-hour prediction and CSV prediction-history storage."""

from pathlib import Path

import joblib
import pandas as pd

from config import (
    CURRENCY_SYMBOL,
    ELECTRICITY_RATE,
    MODEL_PATH,
    PREDICTION_HISTORY_PATH,
)
from backend.energy_analysis import reading_interval_hours
from backend.train_model import FEATURE_COLUMNS


def load_model(model_path: Path = MODEL_PATH) -> dict:
    """Load a previously trained model, with a clear missing-model message."""
    model_path = Path(model_path)
    if not model_path.is_file():
        raise FileNotFoundError(
            f"Trained model not found: {model_path}. Run `python -m backend.train_model`."
        )
    try:
        bundle = joblib.load(model_path)
    except (OSError, EOFError, ValueError) as error:
        raise ValueError(f"Could not load trained model {model_path}: {error}") from error
    if not isinstance(bundle, dict) or "model" not in bundle or "metrics" not in bundle:
        raise ValueError(f"Trained model file has an invalid format: {model_path}")
    return bundle


def create_next_hour_features(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Build the forecast row using only timestamps and readings already observed."""
    ordered = data.sort_values("Timestamp").reset_index(drop=True)
    if len(ordered) < 24:
        raise ValueError("At least 24 readings are required to make a next-hour prediction.")
    last_timestamp = pd.Timestamp(ordered.iloc[-1]["Timestamp"])
    forecast_time = last_timestamp + pd.Timedelta(hours=reading_interval_hours(ordered))
    power = pd.to_numeric(ordered["Global_active_power"], errors="coerce")
    if power.tail(24).isna().any():
        raise ValueError("Recent power readings are incomplete; prepare the dataset again.")

    features = pd.DataFrame(
        [
            {
                "hour": forecast_time.hour,
                "day": forecast_time.day,
                "day_of_week": forecast_time.day_of_week,
                "month": forecast_time.month,
                "lag_1": float(power.iloc[-1]),
                "lag_2": float(power.iloc[-2]),
                "lag_24": float(power.iloc[-24]),
                "rolling_mean_3": float(power.iloc[-3:].mean()),
            }
        ],
        columns=FEATURE_COLUMNS,
    )
    return features, forecast_time


def record_prediction(
    prediction: dict,
    history_path: Path = PREDICTION_HISTORY_PATH,
) -> None:
    """Persist the latest forecast while keeping target timestamps unique."""
    history_path = Path(history_path)
    row = {
        "generated_at": prediction["generated_at"],
        "target_datetime": prediction["target_datetime"],
        "predicted_power_kw": prediction["predicted_power_kw"],
        "predicted_energy_kwh": prediction["predicted_energy_kwh"],
        "estimated_cost": prediction["estimated_cost"],
    }
    try:
        history_path.parent.mkdir(parents=True, exist_ok=True)
        if history_path.is_file():
            history = pd.read_csv(history_path)
            if "target_datetime" not in history.columns:
                raise ValueError(
                    f"Prediction history is missing target_datetime: {history_path}"
                )
            history = pd.concat([history, pd.DataFrame([row])], ignore_index=True)
        else:
            history = pd.DataFrame([row])
        history = history.drop_duplicates(subset=["target_datetime"], keep="last")
        history.to_csv(history_path, index=False)
    except (OSError, UnicodeError, pd.errors.ParserError) as error:
        raise OSError(f"Could not update prediction history {history_path}: {error}") from error


def predict_next_hour(data: pd.DataFrame, bundle: dict | None = None) -> dict:
    """Predict next-hour power and energy, then save the forecast to CSV."""
    if bundle is None:
        bundle = load_model()
    features, forecast_time = create_next_hour_features(data)
    model = bundle["model"]
    predicted_power = max(0.0, float(model.predict(features)[0]))
    interval_hours = reading_interval_hours(data)
    prediction = {
        "generated_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "target_datetime": forecast_time.isoformat(timespec="seconds"),
        "predicted_power_kw": predicted_power,
        "predicted_energy_kwh": predicted_power * interval_hours,
        "estimated_cost": predicted_power * interval_hours * ELECTRICITY_RATE,
        "electricity_rate": ELECTRICITY_RATE,
        "currency_symbol": CURRENCY_SYMBOL,
        "unit": "kW",
        "energy_unit": "kWh",
        "model_metrics": bundle["metrics"],
    }
    record_prediction(prediction)
    return prediction


def comparison_data(bundle: dict, data: pd.DataFrame, limit: int = 72) -> list[dict]:
    """Return chronological held-out actual and predicted values for charting."""
    from backend.train_model import create_features

    featured = create_features(data)
    split_index = int(len(featured) * 0.8)
    tested = featured.iloc[split_index:]
    if tested.empty:
        return []
    predictions = bundle["model"].predict(tested[FEATURE_COLUMNS])
    start = max(0, len(tested) - limit)
    return [
        {
            "timestamp": pd.Timestamp(tested.iloc[index]["Timestamp"]).isoformat(
                timespec="seconds"
            ),
            "actual_power_kw": float(tested.iloc[index]["Global_active_power"]),
            "predicted_power_kw": float(predictions[index]),
        }
        for index in range(start, len(tested))
    ]
