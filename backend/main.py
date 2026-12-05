from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from schemas import OptimizeRequest, OptimizeResponse
from simulation import get_scenario
from clustering import cluster_requests
from optimizer import solve_routes
from mock_data import generate_mock_requests

app = FastAPI(title="LastMileNet")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/simulations")
def run_simulation(req: dict):
    scenario = req.get("scenario", "normal")
    config = get_scenario(scenario)
    
    # DEMO HACK: Scale demand for Peak/Rainfall to force unserved passengers
    passenger_count = 60
    if scenario == "peak":
        passenger_count = 100  # 100 passengers will exceed the 72 capacity
    elif scenario == "rainfall":
        passenger_count = 120
    
    passengers = generate_mock_requests(count=passenger_count)
    clusters = cluster_requests(passengers)
    
    max_shuttles = req.get("max_shuttles", 5)
    capacity = req.get("shuttle_capacity", 20)
    
    routes = solve_routes(
        clusters=clusters, 
        num_vehicles=max_shuttles, 
        capacity=capacity, 
        traffic_multiplier=config["traffic_multiplier"]
    )
    
    formatted_routes = []
    for r in routes:
        formatted_routes.append({
            "vehicle_id": r["shuttle_id"],
            "passenger_count": r.get("load", 0),
            "stop_ids": [f"stop_{i}" for i in range(len(r["stops"]))],
            "coordinates": [{"latitude": lat, "longitude": lon} for lat, lon in r["stops"]]
        })

    total_capacity = len(routes) * capacity
    total_served = min(len(passengers), total_capacity)
    total_unserved = max(0, len(passengers) - total_capacity)

    # Dynamic wait time
    base_wait = 5
    if scenario == "peak":
        base_wait = 15
    elif scenario == "rainfall":
        base_wait = 25

    return {
        "status": "success",
        "summary": {
            "total_demand": len(passengers),
            "passengers_served": total_served,
            "average_wait_minutes": base_wait, 
            "vehicles_used": len(routes),
            "unserved_passengers": total_unserved
        },
        "routes": formatted_routes
    }

@app.post("/optimize", response_model=OptimizeResponse)
def optimize(req: OptimizeRequest):
    config = get_scenario(req.scenario)
    passengers = generate_mock_requests(count=60)
    clusters = cluster_requests(passengers)
    
    routes = solve_routes(
        clusters=clusters, 
        num_vehicles=req.max_shuttles, 
        capacity=req.shuttle_capacity, 
        traffic_multiplier=config["traffic_multiplier"]
    )
    
    total_capacity = len(routes) * req.shuttle_capacity
    total_served = min(len(passengers), total_capacity)
    total_unserved = max(0, len(passengers) - total_capacity)

    return {
        "scenario": req.scenario,
        "clusters": clusters,
        "routes": [
            {
                "shuttle_id": r["shuttle_id"],
                "stops": r["stops"],
                "load": r.get("load", 0),
                "distance_km": r["distance_km"]
            } for r in routes
        ],
        "summary": {
            "shuttles_used": len(routes), 
            "total_passengers": len(passengers),
            "served": total_served,
            "unserved": total_unserved,
            "traffic_multiplier": config["traffic_multiplier"]
        }
    }