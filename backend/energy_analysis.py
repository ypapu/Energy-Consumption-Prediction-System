"""Energy and cost calculations shared by the API endpoints."""

import numpy as np
import pandas as pd


def reading_interval_hours(data: pd.DataFrame) -> float:
    """Return the median positive interval between timestamps, in hours."""
    timestamps = pd.to_datetime(data["Timestamp"]).sort_values()
    intervals = timestamps.diff().dt.total_seconds().dropna() / 3600
    intervals = intervals[intervals > 0]
    if intervals.empty:
        return 1.0
    return float(intervals.median())


def add_energy_column(data: pd.DataFrame) -> pd.DataFrame:
    """Attach estimated kWh per reading based on the dataset's sampling interval."""
    result = data.copy()
    result["Energy_kWh"] = (
        pd.to_numeric(result["Global_active_power"], errors="coerce")
        * reading_interval_hours(result)
    )
    return result


def daily_energy(data: pd.DataFrame) -> pd.DataFrame:
    """Aggregate reading power into daily estimated energy totals."""
    readings = add_energy_column(data)
    readings["Date"] = pd.to_datetime(readings["Timestamp"]).dt.strftime("%Y-%m-%d")
    return (
        readings.groupby("Date", as_index=False)
        .agg(
            energy_kwh=("Energy_kWh", "sum"),
            average_power_kw=("Global_active_power", "mean"),
            readings=("Global_active_power", "count"),
        )
    )


def hourly_energy(data: pd.DataFrame) -> pd.DataFrame:
    """Aggregate one simulated date into hourly energy totals."""
    readings = add_energy_column(data)
    readings["Hour"] = pd.to_datetime(readings["Timestamp"]).dt.hour
    return (
        readings.groupby("Hour", as_index=False)
        .agg(
            energy_kwh=("Energy_kWh", "sum"),
            average_power_kw=("Global_active_power", "mean"),
            readings=("Global_active_power", "count"),
        )
    )


def scalar(value: object) -> float:
    """Return a finite, JSON-safe numeric value."""
    number = float(value)
    return number if np.isfinite(number) else 0.0
