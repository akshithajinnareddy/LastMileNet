"""LastMileNet integrated FastAPI application."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

if __package__:
    from .clustering import cluster_passengers
    from .prediction import predict_next_15_min, train_demand_model
    from .schemas import OptimizeRequest, OptimizeResponse
    from .simulation import get_scenario
else:  # Support ``python backend/main.py`` from the repository root.
    from clustering import cluster_passengers
    from prediction import predict_next_15_min, train_demand_model
    from schemas import OptimizeRequest, OptimizeResponse
    from simulation import get_scenario


app = FastAPI(title="LastMileNet API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

trained_model, model_report = train_demand_model()


class ForecastRequest(BaseModel):
    hour_of_day: float = Field(ge=0, lt=24)
    day_of_week: int = Field(ge=0, le=6)
    rainfall_intensity: float = Field(ge=0)
    recent_passenger_demand: float = Field(ge=0)
    expected_metro_arrivals: int = Field(ge=0)


class Passenger(BaseModel):
    passenger_id: str = Field(min_length=1)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class ClusterRequest(BaseModel):
    passengers: list[Passenger]
    eps_km: float = Field(default=0.5, gt=0)
    min_samples: int = Field(default=2, ge=1)


@app.get("/health")
def health():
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
        return predict_next_15_min(
            trained_model,
            hour_of_day=request.hour_of_day,
            day_of_week=request.day_of_week,
            rainfall_intensity=request.rainfall_intensity,
            recent_passenger_demand=request.recent_passenger_demand,
            expected_metro_arrivals=request.expected_metro_arrivals,
        )
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/cluster")
def cluster(request: ClusterRequest):
    try:
        return cluster_passengers(
            [passenger.model_dump() for passenger in request.passengers],
            eps_km=request.eps_km,
            min_samples=request.min_samples,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/optimize", response_model=OptimizeResponse)
def optimize(req: OptimizeRequest):
    """Cluster the demo requests and return the existing optimization payload."""
    config = get_scenario(req.scenario)
    fake_requests = [
        {"lat": 12.9141, "lon": 77.5018},
        {"lat": 12.9142, "lon": 77.5019},
        {"lat": 12.9080, "lon": 77.5102},
        {"lat": 12.9081, "lon": 77.5103},
        {"lat": 12.9200, "lon": 77.4900},
    ]
    cluster_result = cluster_passengers(
        [
            {
                "passenger_id": f"p{i + 1}",
                "latitude": passenger["lat"],
                "longitude": passenger["lon"],
            }
            for i, passenger in enumerate(fake_requests)
        ],
        eps_km=0.5,
        min_samples=2,
    )

    # Keep the existing mock routing response shape until live route solving is wired in.
    mock_routes = [
        {
            "shuttle_id": "s_1",
            "stops": [[12.9141, 77.5018], [12.9080, 77.5102]],
            "load": 4,
            "distance_km": 4.2,
        }
    ]

    clusters = [
        {
            "cluster_id": summary["cluster_id"],
            "center": [summary["centroid"]["latitude"], summary["centroid"]["longitude"]],
            "passengers": summary["passenger_count"],
        }
        for summary in cluster_result["cluster_summaries"]
    ]

    return {
        "scenario": req.scenario,
        "clusters": clusters,
        "routes": mock_routes,
        "summary": {
            "shuttles_used": 1,
            "total_passengers": len(fake_requests),
            "traffic_multiplier": config["traffic_multiplier"],
        },
    }
