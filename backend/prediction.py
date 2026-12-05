
"""Passenger demand forecasting using Random Forest.

Synthetic data is illustrative and must not be treated as real Metro data.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error


FEATURES = [
    "hour_of_day",
    "day_of_week",
    "rainfall_intensity",
    "recent_passenger_demand",
    "expected_metro_arrivals",
]

TARGET = "demand_next_15_min"

SYNTHETIC_DATA_LABEL = (
    "SYNTHETIC - illustrative assumptions; not observed station data"
)


@dataclass
class DemandForecastModel:
    model: Any
    mae: float
    baseline_mae: float
    train_rows: int
    test_rows: int
    synthetic_data: bool
    data_label: str


def generate_synthetic_demand(
    days: int = 30,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate reproducible illustrative 15-minute demand records."""

    if days < 2:
        raise ValueError("days must be at least 2")

    rng = np.random.default_rng(seed)

    timestamps = pd.date_range(
        start="2026-01-01",
        periods=days * 24 * 4,
        freq="15min",
    )

    records = []
    recent_demand = 8.0

    for timestamp in timestamps:
        hour = timestamp.hour + timestamp.minute / 60
        day = timestamp.day_of_week

        # Assumed weekday and weekend travel patterns.
        morning_peak = 18 * np.exp(-((hour - 8.5) / 1.8) ** 2)
        evening_peak = 23 * np.exp(-((hour - 18.0) / 2.0) ** 2)
        midday_demand = 7 * np.exp(-((hour - 13.0) / 3.0) ** 2)

        weekday_factor = 1.0 if day < 5 else 0.65
        rainfall = float(rng.choice([0, 0, 0, 1, 2, 3]))
        metro_arrivals = int(rng.integers(0, 5))

        expected_demand = (
            5
            + morning_peak
            + evening_peak
            + midday_demand
        ) * weekday_factor

        expected_demand += rainfall * 1.5
        expected_demand += metro_arrivals * 1.8

        actual_demand = max(
            0,
            expected_demand + rng.normal(0, 2.5),
        )

        records.append({
            "timestamp": timestamp,
            "hour_of_day": hour,
            "day_of_week": day,
            "rainfall_intensity": rainfall,
            "recent_passenger_demand": recent_demand,
            "expected_metro_arrivals": metro_arrivals,
            "demand_next_15_min": round(actual_demand, 2),
            "data_source": SYNTHETIC_DATA_LABEL,
        })

        recent_demand = actual_demand

    return pd.DataFrame(records)


def train_demand_model(
    data: pd.DataFrame | None = None,
    test_fraction: float = 0.2,
    seed: int = 42,
    n_estimators: int = 200,
) -> tuple[DemandForecastModel, dict]:
    """Train Random Forest using chronological train/test splitting."""

    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    if not isinstance(n_estimators, int) or isinstance(n_estimators, bool) or n_estimators < 1:
        raise ValueError("n_estimators must be a positive integer")

    synthetic = data is None

    frame = (
        generate_synthetic_demand(seed=seed)
        if synthetic
        else data.copy()
    )

    required = FEATURES + [TARGET]

    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    if "timestamp" in frame.columns:
        frame = frame.sort_values("timestamp", kind="stable")

    # Coerce input columns before dropping invalid rows so sklearn never receives
    # strings, infinities, or non-numeric values from a caller supplied frame.
    for column in required:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.replace([np.inf, -np.inf], np.nan)
    frame = frame.dropna(subset=required).reset_index(drop=True)

    if frame.empty:
        raise ValueError("No valid numeric records are available for training")

    if len(frame) < 10:
        raise ValueError("At least 10 valid records are required")

    if (frame[FEATURES] < 0).any().any():
        raise ValueError("Training features must be non-negative")
    if not frame["hour_of_day"].between(0, 24, inclusive="left").all():
        raise ValueError("hour_of_day values must be between 0 and 24")
    if not frame["day_of_week"].between(0, 6).all():
        raise ValueError("day_of_week values must be between 0 and 6")
    if not np.equal(frame["day_of_week"], np.floor(frame["day_of_week"])).all():
        raise ValueError("day_of_week values must be integers")
    if (frame["expected_metro_arrivals"] % 1 != 0).any():
        raise ValueError("expected_metro_arrivals values must be integers")
    if (frame[TARGET] < 0).any():
        raise ValueError("Demand targets cannot be negative")

    split_at = int(len(frame) * (1 - test_fraction))

    if split_at < 1 or split_at >= len(frame):
        raise ValueError("Invalid chronological train/test split")

    train = frame.iloc[:split_at]
    test = frame.iloc[split_at:]

    model = RandomForestRegressor(
        n_estimators=n_estimators,
        min_samples_leaf=2,
        random_state=seed,
        n_jobs=-1,
    )

    model.fit(train[FEATURES], train[TARGET])

    predictions = np.maximum(
        0,
        model.predict(test[FEATURES]),
    )

    # Simple baseline: assume next demand equals recent demand.
    baseline_predictions = np.maximum(
        0,
        test["recent_passenger_demand"].to_numpy(),
    )

    mae = float(mean_absolute_error(
        test[TARGET],
        predictions,
    ))

    baseline_mae = float(mean_absolute_error(
        test[TARGET],
        baseline_predictions,
    ))

    data_label = (
        SYNTHETIC_DATA_LABEL
        if synthetic
        else "User-supplied dataset"
    )

    trained = DemandForecastModel(
        model=model,
        mae=mae,
        baseline_mae=baseline_mae,
        train_rows=len(train),
        test_rows=len(test),
        synthetic_data=synthetic,
        data_label=data_label,
    )

    report = {
        "model": "RandomForestRegressor",
        "mae": mae,
        "baseline": "recent-demand persistence",
        "baseline_mae": baseline_mae,
        "train_rows": len(train),
        "test_rows": len(test),
        "split": "chronological",
        "synthetic_data": synthetic,
        "data_label": data_label,
        "warning": (
            "Synthetic-data metrics are prototype checks, "
            "not real-world forecasting accuracy."
            if synthetic else None
        ),
    }

    return trained, report


def predict_next_15_min(
    trained_model: DemandForecastModel,
    hour_of_day: float,
    day_of_week: int,
    rainfall_intensity: float,
    recent_passenger_demand: float,
    expected_metro_arrivals: int,
) -> dict:
    """Predict feeder demand for the next 15-minute interval."""

    values = {
        "hour_of_day": hour_of_day,
        "day_of_week": day_of_week,
        "rainfall_intensity": rainfall_intensity,
        "recent_passenger_demand": recent_passenger_demand,
        "expected_metro_arrivals": expected_metro_arrivals,
    }

    try:
        finite_values = all(np.isfinite(float(value)) for value in values.values())
    except (TypeError, ValueError):
        finite_values = False
    if not finite_values:
        raise ValueError("All inputs must be finite numbers")

    if not isinstance(day_of_week, (int, np.integer)) or isinstance(day_of_week, bool):
        raise ValueError("day_of_week must be an integer between 0 and 6")
    if not isinstance(expected_metro_arrivals, (int, np.integer)) or isinstance(expected_metro_arrivals, bool):
        raise ValueError("expected_metro_arrivals must be a non-negative integer")

    hour_of_day = float(hour_of_day)
    rainfall_intensity = float(rainfall_intensity)
    recent_passenger_demand = float(recent_passenger_demand)
    if not 0 <= hour_of_day < 24:
        raise ValueError("hour_of_day must be between 0 and 24")
    if not 0 <= day_of_week <= 6:
        raise ValueError("day_of_week must be between 0 and 6")
    values = {
        "hour_of_day": hour_of_day,
        "day_of_week": int(day_of_week),
        "rainfall_intensity": rainfall_intensity,
        "recent_passenger_demand": recent_passenger_demand,
        "expected_metro_arrivals": int(expected_metro_arrivals),
    }

    if any(v < 0 for k, v in values.items()
           if k != "hour_of_day" and k != "day_of_week"):
        raise ValueError("Demand, rainfall and arrivals cannot be negative")

    input_frame = pd.DataFrame(
        [{name: float(value) for name, value in values.items()}],
        columns=FEATURES,
    )

    prediction = float(trained_model.model.predict(input_frame)[0])
    if not np.isfinite(prediction):
        raise ValueError("The demand model returned a non-finite prediction")
    prediction = max(0.0, prediction)

    return {
        "estimated_feeder_demand_next_15_min": round(prediction, 2),
        "unit": "passengers per 15 minutes",
        "data_label": trained_model.data_label,
    }
