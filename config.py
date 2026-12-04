"""Project paths and adjustable electricity pricing."""

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"
PROCESSED_DIR = BASE_DIR / "data_processed"
MODEL_DIR = BASE_DIR / "models"

SAMPLE_DATA_PATH = DATASET_DIR / "energy_consumption.csv"
CLEAN_DATA_PATH = PROCESSED_DIR / "cleaned_energy_data.csv"
PREDICTION_HISTORY_PATH = PROCESSED_DIR / "prediction_history.csv"
MODEL_PATH = MODEL_DIR / "energy_model.pkl"

# Example residential tariff in Indian rupees per kilowatt-hour. Adjust as needed.
ELECTRICITY_RATE = 8.0
CURRENCY_SYMBOL = "₹"
SIMULATION_INTERVAL_SECONDS = 5

