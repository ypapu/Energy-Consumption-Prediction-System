"""Read, validate, and clean the local sample energy CSV."""

from pathlib import Path

import pandas as pd

from config import CLEAN_DATA_PATH, SAMPLE_DATA_PATH


NUMERIC_COLUMNS = [
    "Voltage",
    "Global_active_power",
    "Global_reactive_power",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3",
]
REQUIRED_COLUMNS = ["Date", "Time", *NUMERIC_COLUMNS]
CLEAN_COLUMNS = ["Timestamp", *REQUIRED_COLUMNS]


def prepare_dataset(
    source_path: Path = SAMPLE_DATA_PATH,
    output_path: Path = CLEAN_DATA_PATH,
) -> pd.DataFrame:
    """Clean an existing sample CSV and save it without changing the source."""
    source_path = Path(source_path)
    output_path = Path(output_path)
    if not source_path.is_file():
        raise FileNotFoundError(
            f"Sample dataset not found: {source_path}. "
            "Create dataset/energy_consumption.csv before starting the application."
        )

    try:
        with source_path.open("r", encoding="utf-8-sig") as source_file:
            header = source_file.readline()
        delimiter = "," if header.count(",") >= header.count(";") else ";"
        raw = pd.read_csv(
            source_path,
            sep=delimiter,
            na_values=["?", "", "nan", "NaN", "null", "NULL"],
            keep_default_na=True,
        )
    except (OSError, UnicodeError, pd.errors.ParserError) as error:
        raise ValueError(f"Could not read sample dataset {source_path}: {error}") from error

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in raw.columns]
    if missing_columns:
        raise ValueError(
            "Sample dataset is missing required columns: " + ", ".join(missing_columns)
        )

    data = raw[REQUIRED_COLUMNS].copy()
    data["Timestamp"] = pd.to_datetime(
        data["Date"].astype(str).str.strip() + " " + data["Time"].astype(str).str.strip(),
        dayfirst=True,
        errors="coerce",
    )
    data = (
        data.dropna(subset=["Timestamp"])
        .drop_duplicates(subset=["Timestamp"], keep="last")
        .sort_values("Timestamp")
        .reset_index(drop=True)
    )
    if data.empty:
        raise ValueError("The sample dataset contains no valid date/time readings.")

    for column in NUMERIC_COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")
        if data[column].notna().sum() == 0:
            raise ValueError(f"The sample dataset has no valid values in {column}.")
        data[column] = data[column].interpolate(limit_direction="both")
        data[column] = data[column].ffill().bfill()

    if data.empty:
        raise ValueError("No usable readings remain after cleaning the sample dataset.")

    data["Date"] = data["Timestamp"].dt.strftime("%Y-%m-%d")
    data["Time"] = data["Timestamp"].dt.strftime("%H:%M:%S")
    data = data[CLEAN_COLUMNS]
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        data.to_csv(output_path, index=False)
    except OSError as error:
        raise OSError(f"Could not save cleaned dataset to {output_path}: {error}") from error
    return data


def load_cleaned_data(
    cleaned_path: Path = CLEAN_DATA_PATH,
    source_path: Path = SAMPLE_DATA_PATH,
) -> pd.DataFrame:
    """Load cleaned data, preparing it from the required source CSV if needed."""
    cleaned_path = Path(cleaned_path)
    source_path = Path(source_path)
    if not cleaned_path.is_file():
        prepare_dataset(source_path, cleaned_path)
    elif source_path.is_file() and source_path.stat().st_mtime > cleaned_path.stat().st_mtime:
        prepare_dataset(source_path, cleaned_path)

    try:
        data = pd.read_csv(cleaned_path, parse_dates=["Timestamp"])
    except (OSError, UnicodeError, pd.errors.ParserError, ValueError) as error:
        raise ValueError(f"Could not load cleaned dataset {cleaned_path}: {error}") from error
    missing_columns = [column for column in CLEAN_COLUMNS if column not in data.columns]
    if missing_columns:
        raise ValueError(
            "Cleaned dataset is missing required columns: " + ", ".join(missing_columns)
        )
    data = data.dropna(subset=["Timestamp"]).sort_values("Timestamp").reset_index(drop=True)
    if data.empty:
        raise ValueError(f"Cleaned dataset contains no valid readings: {cleaned_path}")
    return data


if __name__ == "__main__":
    cleaned = prepare_dataset()
    print(f"Saved {len(cleaned):,} cleaned readings to {CLEAN_DATA_PATH}")
