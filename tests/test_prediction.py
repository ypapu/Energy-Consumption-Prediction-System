import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from backend.data_preprocessing import NUMERIC_COLUMNS, prepare_dataset
from backend.prediction import create_next_hour_features, record_prediction
from backend.train_model import FEATURE_COLUMNS, create_features, train_and_save_model


def sample_frame(count=120):
    timestamps = pd.date_range("2025-01-01", periods=count, freq="h")
    hour = timestamps.hour.to_numpy()
    power = 0.7 + 0.45 * np.sin((hour - 7) * np.pi / 12) ** 2
    power += 0.08 * np.sin(np.arange(count) / 8)
    frame = pd.DataFrame(
        {
            "Timestamp": timestamps,
            "Date": timestamps.strftime("%Y-%m-%d"),
            "Time": timestamps.strftime("%H:%M:%S"),
            "Global_active_power": power,
        }
    )
    for column in NUMERIC_COLUMNS:
        if column != "Global_active_power":
            frame[column] = 230.0 if column == "Voltage" else 1.0
    return frame[["Timestamp", "Date", "Time", *NUMERIC_COLUMNS]]


class PredictionTests(unittest.TestCase):
    def test_features_use_only_prior_readings(self):
        readings = sample_frame(60)
        features = create_features(readings)
        first = features.iloc[0]
        self.assertEqual(first["Timestamp"], readings.iloc[24]["Timestamp"])
        self.assertAlmostEqual(first["lag_1"], readings.iloc[23]["Global_active_power"])
        self.assertAlmostEqual(first["lag_2"], readings.iloc[22]["Global_active_power"])
        self.assertAlmostEqual(first["lag_24"], readings.iloc[0]["Global_active_power"])
        self.assertEqual(list(features[FEATURE_COLUMNS].columns), FEATURE_COLUMNS)

    def test_model_uses_chronological_test_split_and_predicts_next_hour(self):
        readings = sample_frame()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "energy_model.pkl"
            bundle = train_and_save_model(readings, path)
            self.assertTrue(path.is_file())
            self.assertGreater(bundle["metrics"]["training_rows"], 0)
            self.assertGreater(bundle["metrics"]["testing_rows"], 0)
            self.assertEqual(
                bundle["metrics"]["training_rows"] + bundle["metrics"]["testing_rows"],
                len(create_features(readings)),
            )
            features, forecast_time = create_next_hour_features(readings)
            self.assertEqual(forecast_time, readings.iloc[-1]["Timestamp"] + pd.Timedelta(hours=1))
            self.assertEqual(list(features.columns), FEATURE_COLUMNS)

    def test_preprocessing_fills_invalid_values_and_preserves_original(self):
        readings = sample_frame(4)
        rows = readings.copy()
        rows.loc[1, "Global_active_power"] = np.nan
        rows = rows.drop(columns="Timestamp")
        rows.loc[3, "Time"] = rows.loc[2, "Time"]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "sample.csv"
            output = Path(directory) / "clean.csv"
            rows.to_csv(source, sep=";", index=False)
            original_bytes = source.read_bytes()
            cleaned = prepare_dataset(source, output)
            self.assertEqual(source.read_bytes(), original_bytes)
            self.assertEqual(len(cleaned), 3)
            self.assertTrue(cleaned["Timestamp"].notna().all())
            self.assertTrue(cleaned["Global_active_power"].notna().all())
            self.assertAlmostEqual(
                cleaned.iloc[1]["Global_active_power"],
                (readings.iloc[0]["Global_active_power"] + readings.iloc[3]["Global_active_power"]) / 2,
            )

    def test_preprocessing_reports_missing_source_file(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.csv"
            with self.assertRaisesRegex(FileNotFoundError, "Sample dataset not found"):
                prepare_dataset(missing, Path(directory) / "clean.csv")

    def test_prediction_history_deduplicates_target_timestamps(self):
        row = {
            "generated_at": "2025-01-01T00:00:00",
            "target_datetime": "2025-01-01T01:00:00",
            "predicted_power_kw": 1.0,
            "predicted_energy_kwh": 1.0,
            "estimated_cost": 8.0,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.csv"
            record_prediction(row, path)
            record_prediction({**row, "predicted_power_kw": 1.5}, path)
            history = pd.read_csv(path)
            self.assertEqual(len(history), 1)
            self.assertEqual(history.iloc[0]["predicted_power_kw"], 1.5)


if __name__ == "__main__":
    unittest.main()
