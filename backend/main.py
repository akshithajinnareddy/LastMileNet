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

# --- THE NEW ENDPOINT SHREYA ASKED FOR ---
@app.post("/api/simulations")
def run_simulation(req: dict):
    scenario = req.get("scenario", "normal")
    config = get_scenario(scenario)
    
    passengers = generate_mock_requests(count=60)
    clusters = cluster_requests(passengers)
    
    # We pass the requested fleet size, or fallback to the scenario default
    max_shuttles = req.get("max_shuttles", config["max_shuttles"])
    capacity = req.get("shuttle_capacity", 20)
    
    routes = solve_routes(
        clusters=clusters, 
        num_vehicles=max_shuttles, 
        capacity=capacity, 
        traffic_multiplier=config["traffic_multiplier"]
    )
    
    # --- REFORMAT THE DATA TO MATCH SHREYA'S EXACT REQUIREMENTS ---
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

    return {
        "status": "success",
        "summary": {
            "total_demand": len(passengers),
            "passengers_served": total_served,
            "average_wait_minutes": 0,  # Hardcoded to 0 as requested
            "vehicles_used": len(routes)
        },
        "routes": formatted_routes
    }

# --- KEEP THE OLD ENDPOINT SO TANISHQ'S TESTS DON'T BREAK ---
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