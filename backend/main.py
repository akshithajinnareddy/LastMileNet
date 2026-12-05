from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

if __package__:
    from . import schemas
    from .clustering import cluster_requests
    from .mock_data import generate_mock_requests
    from .optimizer import plan_routes
    from .simulation import get_scenario
else:
    import schemas
    from clustering import cluster_requests
    from mock_data import generate_mock_requests
    from optimizer import plan_routes
    from simulation import get_scenario

app = FastAPI(title="LastMileNet")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"status": "ok"}


def _plan_clustered_requests(req: schemas.OptimizeRequest):
    config = get_scenario(req.scenario)
    passengers = generate_mock_requests(count=60)
    clusters = cluster_requests(passengers)
    fleet_size = req.max_shuttles if req.max_shuttles is not None else config["max_shuttles"]
    plan = plan_routes(clusters, fleet_size, req.shuttle_capacity, config["traffic_multiplier"],
                       schemas.STATION_COORDINATES[req.station])
    return clusters, len(passengers), plan, config["traffic_multiplier"]


@app.post("/optimize", response_model=schemas.OptimizeResponse)
def optimize(req: schemas.OptimizeRequest):
    clusters, total, plan, traffic_multiplier = _plan_clustered_requests(req)
    served = sum(route["load"] for route in plan.routes)
    return {
        "scenario": req.scenario,
        "status": plan.status,
        "clusters": clusters,
        "routes": plan.routes,
        "summary": {
            "shuttles_used": len(plan.routes),
            "total_passengers": total,
            "passengers_served": served,
            "passengers_unserved": total - served,
            "served": served,
            "unserved": total - served,
            "traffic_multiplier": traffic_multiplier,
        },
    }


@app.post("/api/simulations", response_model=schemas.SimulationResponse)
def run_simulation(req: schemas.SimulationRequest | schemas.LegacySimulationRequest):
    depot = schemas.STATION_COORDINATES[req.station]
    if isinstance(req, schemas.LegacySimulationRequest):
        _, total, plan, _ = _plan_clustered_requests(req)
    else:
        demand = [{
            "cluster_id": point.stop_id,
            "center": (point.latitude, point.longitude),
            "passengers": point.expected_passengers,
        } for point in req.demand_points]
        plan = plan_routes(demand, req.fleet_size, req.vehicle_capacity, 1.0, depot)
        total = sum(point.expected_passengers for point in req.demand_points)
    served = sum(route["load"] for route in plan.routes)
    return {
        "simulation_id": str(uuid4()),
        "created_at": datetime.now(timezone.utc),
        "status": plan.status,
        "summary": {
            "total_demand": total,
            "passengers_served": served,
            "passengers_unserved": total - served,
            "vehicles_used": len(plan.routes),
        },
        "routes": [{
            "vehicle_id": route["shuttle_id"],
            "stop_ids": route["stop_ids"],
            "coordinates": [{"latitude": lat, "longitude": lon} for lat, lon in (depot, *route["stops"], depot)],
            "passenger_count": route["load"],
        } for route in plan.routes],
    }
