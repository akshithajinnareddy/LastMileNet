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

@app.post("/optimize", response_model=OptimizeResponse)
def optimize(req: OptimizeRequest):
    config = get_scenario(req.scenario)
    
    # Generate 60 passengers
    passengers = generate_mock_requests(count=60)
    
    # Run DBSCAN
    clusters = cluster_requests(passengers)
    
    # Run OR-Tools
    routes = solve_routes(
        clusters=clusters, 
        num_vehicles=config["max_shuttles"], 
        capacity=req.shuttle_capacity, 
        traffic_multiplier=config["traffic_multiplier"]
    )
    
    return {
        "scenario": req.scenario,
        "clusters": clusters,
        "routes": routes,
        "summary": {
            "shuttles_used": len(routes), 
            "total_passengers": len(passengers),
            "traffic_multiplier": config["traffic_multiplier"]
        }
    }