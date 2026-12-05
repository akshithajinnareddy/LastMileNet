"""FastAPI entry point for forecast-driven LastMileNet optimization."""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

if __package__:
    from .clustering import cluster_passengers, optimizer_clusters_from_result
    from .mock_data import generate_requests
    from .optimizer import Passenger as SimulationPassenger, solve_routes
    from .prediction import predict_next_15_min, train_demand_model
    from .schemas import OptimizeRequest, OptimizeResponse, SimulationRequest
    from .simulation import SimulationConfig, get_scenario, simulate
else:  # Support ``python backend/main.py`` from the repository root.
    from clustering import cluster_passengers, optimizer_clusters_from_result
    from mock_data import generate_requests
    from optimizer import Passenger as SimulationPassenger, solve_routes
    from prediction import predict_next_15_min, train_demand_model
    from schemas import OptimizeRequest, OptimizeResponse, SimulationRequest
    from simulation import SimulationConfig, get_scenario, simulate


app = FastAPI(title="LastMileNet", version="1.1.0")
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


def _run_pipeline(
    *,
    scenario: str,
    fleet_size: int,
    vehicle_capacity: int,
    hour_of_day: float,
    day_of_week: int,
    rainfall_intensity: float,
    recent_passenger_demand: float,
    expected_metro_arrivals: int,
    demand_points: list[dict] | None = None,
    duration_minutes: int = 60,
    depot: tuple[float, float] = (12.9197, 77.4992),
) -> dict:
    """Run the shared Random Forest -> DBSCAN -> OR-Tools workflow."""
    scenario_config = get_scenario(scenario)
    model_rainfall = rainfall_intensity
    if scenario == "rainfall" and model_rainfall == 0:
        model_rainfall = 2.0

    forecast = predict_next_15_min(
        trained_model,
        hour_of_day=hour_of_day,
        day_of_week=day_of_week,
        rainfall_intensity=model_rainfall,
        recent_passenger_demand=recent_passenger_demand,
        expected_metro_arrivals=expected_metro_arrivals,
    )
    raw_prediction = forecast["estimated_feeder_demand_next_15_min"]
    generated_count = max(0, round(raw_prediction * scenario_config["demand_multiplier"]))

    requests = generate_requests(
        generated_count,
        demand_points=demand_points,
        duration_minutes=duration_minutes,
    )
    cluster_details = cluster_passengers(
        [
            {"passenger_id": r["passenger_id"], "latitude": r["lat"], "longitude": r["lon"]}
            for r in requests
        ],
        eps_km=0.5,
        min_samples=2,
    ) if requests else {"passengers": [], "cluster_summaries": [], "noise_passenger_ids": []}
    clusters = optimizer_clusters_from_result(requests, cluster_details)

    vehicle_limit = min(fleet_size, scenario_config["max_shuttles"])
    routes = solve_routes(
        clusters=clusters,
        num_vehicles=vehicle_limit,
        capacity=vehicle_capacity,
        traffic_multiplier=scenario_config["traffic_multiplier"],
        depot=depot,
    ) if clusters else []

    simulated_passengers = [
        SimulationPassenger(
            id=request["passenger_id"],
            latitude=request["lat"],
            longitude=request["lon"],
            cluster_id=0,
            arrival_time=request.get("arrival_time", 0),
        )
        for request in requests
    ]
    simulation_result = simulate(
        simulated_passengers,
        SimulationConfig(
            depot=depot,
            duration_minutes=max(1, duration_minutes),
            fleet_size=vehicle_limit,
            vehicle_capacity=vehicle_capacity,
        ),
        "dynamic",
    )

    return {
        "forecast": forecast,
        "predicted_demand": generated_count,
        "requests": requests,
        "clusters": clusters,
        "cluster_details": cluster_details,
        "routes": routes,
        "simulation": simulation_result,
        "scenario_config": scenario_config,
    }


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
        return predict_next_15_min(trained_model, **request.model_dump())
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
    try:
        result = _run_pipeline(
            scenario=req.scenario,
            fleet_size=req.max_shuttles,
            vehicle_capacity=req.shuttle_capacity,
            hour_of_day=req.hour_of_day,
            day_of_week=req.day_of_week,
            rainfall_intensity=req.rainfall_intensity,
            recent_passenger_demand=req.recent_passenger_demand,
            expected_metro_arrivals=req.expected_metro_arrivals,
        )
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return {
        "scenario": req.scenario,
        "clusters": result["clusters"],
        "routes": result["routes"],
        "summary": {
            "shuttles_used": len(result["routes"]),
            "total_passengers": result["predicted_demand"],
            "passengers_served": sum(route["load"] for route in result["routes"]),
            "passengers_unserved": max(
                0,
                result["predicted_demand"] - sum(route["load"] for route in result["routes"]),
            ),
            "predicted_demand": result["predicted_demand"],
            "forecast": result["forecast"],
            "traffic_multiplier": result["scenario_config"]["traffic_multiplier"],
            "data_label": result["forecast"]["data_label"],
        },
    }


@app.post("/api/simulations")
def create_simulation(req: SimulationRequest):
    demand_points = [point.model_dump() for point in req.demand_points]
    try:
        result = _run_pipeline(
            scenario="rainfall" if req.rainfall_intensity > 0 else "normal",
            fleet_size=req.fleet_size,
            vehicle_capacity=req.vehicle_capacity,
            hour_of_day=req.hour_of_day,
            day_of_week=req.day_of_week,
            rainfall_intensity=req.rainfall_intensity,
            recent_passenger_demand=sum(p["expected_passengers"] for p in demand_points),
            expected_metro_arrivals=len(demand_points),
            demand_points=demand_points,
            duration_minutes=req.simulation_duration_minutes,
            depot=(
                req.depot_latitude if req.depot_latitude is not None else demand_points[0]["latitude"],
                req.depot_longitude if req.depot_longitude is not None else demand_points[0]["longitude"],
            ),
        )
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    served = sum(route["load"] for route in result["routes"])
    api_routes = [
        {
            "vehicle_id": route["shuttle_id"],
            "stop_ids": [],
            "coordinates": [
                {"latitude": stop[0], "longitude": stop[1]}
                for stop in route["stops"]
            ],
            "passenger_count": route["load"],
        }
        for route in result["routes"]
    ]
    return {
        "simulation_id": f"sim-{uuid4().hex[:12]}",
        "status": "completed",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_demand": result["predicted_demand"],
            "passengers_served": served,
            "average_wait_minutes": result["simulation"].metrics.average_wait_minutes,
            "vehicles_used": len(api_routes),
            "data_label": result["forecast"]["data_label"],
        },
        "routes": api_routes,
    }
