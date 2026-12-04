"""Train and evaluate the next-hour Linear Regression model."""

from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

from config import CLEAN_DATA_PATH, MODEL_PATH
from backend.data_preprocessing import load_cleaned_data


FEATURE_COLUMNS = [
    "hour",
    "day",
    "day_of_week",
    "month",
    "lag_1",
    "lag_2",
    "lag_24",
    "rolling_mean_3",
]
TARGET_COLUMN = "Global_active_power"


def create_features(data: pd.DataFrame) -> pd.DataFrame:
    """Build timestamp and strictly historical power features for each reading."""
    frame = data[["Timestamp", TARGET_COLUMN]].copy()
    frame["hour"] = frame["Timestamp"].dt.hour
    frame["day"] = frame["Timestamp"].dt.day
    frame["day_of_week"] = frame["Timestamp"].dt.day_of_week
    frame["month"] = frame["Timestamp"].dt.month
    power = frame[TARGET_COLUMN]
    frame["lag_1"] = power.shift(1)
    frame["lag_2"] = power.shift(2)
    frame["lag_24"] = power.shift(24)
    frame["rolling_mean_3"] = power.shift(1).rolling(window=3, min_periods=3).mean()
    return frame.dropna(subset=FEATURE_COLUMNS + [TARGET_COLUMN]).reset_index(drop=True)


def train_and_save_model(
    data: pd.DataFrame | None = None,
    model_path: Path = MODEL_PATH,
) -> dict:
    """Fit on the earlier portion of the series, evaluate the later portion, and save."""
    if data is None:
        data = load_cleaned_data()
    featured = create_features(data)
    if len(featured) < 30:
        raise ValueError(
            "At least 30 valid readings after lag-feature preparation are required to train."
        )

    split_index = int(len(featured) * 0.8)
    split_index = min(max(split_index, 1), len(featured) - 1)
    x_train = featured.iloc[:split_index][FEATURE_COLUMNS]
    y_train = featured.iloc[:split_index][TARGET_COLUMN]
    x_test = featured.iloc[split_index:][FEATURE_COLUMNS]
    y_test = featured.iloc[split_index:][TARGET_COLUMN]

    model = LinearRegression()
    model.fit(x_train, y_train)
    predicted = model.predict(x_test)
    metrics = {
        "mae_kw": float(mean_absolute_error(y_test, predicted)),
        "rmse_kw": float(np.sqrt(mean_squared_error(y_test, predicted))),
        "training_rows": int(len(x_train)),
        "testing_rows": int(len(x_test)),
    }

    bundle = {
        "model": model,
        "feature_columns": FEATURE_COLUMNS,
        "metrics": metrics,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "training_rows": len(featured),
    }
    model_path = Path(model_path)
    try:
        model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, model_path)
    except OSError as error:
        raise OSError(f"Could not save trained model to {model_path}: {error}") from error
    return bundle


if __name__ == "__main__":
    bundle = train_and_save_model()
    print(f"Saved Linear Regression model to {MODEL_PATH}")
    print(f"Test MAE: {bundle['metrics']['mae_kw']:.3f} kW")
    print(f"Test RMSE: {bundle['metrics']['rmse_kw']:.3f} kW")
