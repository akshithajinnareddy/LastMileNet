
"""LastMileNet FastAPI application."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend.prediction import (
    train_demand_model,
    predict_next_15_min,
)

from backend.clustering import cluster_passengers


app = FastAPI(
    title="LastMileNet API",
    version="1.0.0",
)


# Train the forecasting model when the API starts.
trained_model, model_report = train_demand_model()


class ForecastRequest(BaseModel):
    hour_of_day: float = Field(ge=0, le=23.99)
    day_of_week: int = Field(ge=0, le=6)
    rainfall_intensity: float = Field(ge=0)
    recent_passenger_demand: float = Field(ge=0)
    expected_metro_arrivals: float = Field(ge=0)


class Passenger(BaseModel):
    passenger_id: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class ClusterRequest(BaseModel):
    passengers: list[Passenger]
    eps_km: float = Field(default=0.5, gt=0)
    min_samples: int = Field(default=2, ge=1)


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/ml/status")
def ml_status():
    return {
        "forecasting": "ready",
        "clustering": "ready",
        "model_report": model_report,
    }


@app.post("/api/forecast")
def forecast(request: ForecastRequest):
    try:
        result = predict_next_15_min(
            trained_model,
            hour_of_day=request.hour_of_day,
            day_of_week=request.day_of_week,
            rainfall_intensity=request.rainfall_intensity,
            recent_passenger_demand=request.recent_passenger_demand,
            expected_metro_arrivals=request.expected_metro_arrivals,
        )
        return result

    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/cluster")
def cluster(request: ClusterRequest):
    try:
        passengers = [
            passenger.model_dump()
            for passenger in request.passengers
        ]

        return cluster_passengers(
            passengers,
            eps_km=request.eps_km,
            min_samples=request.min_samples,
        )

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
