from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

if __package__:
    from .clustering import cluster_requests
    from .schemas import OptimizeRequest, OptimizeResponse
    from .simulation import get_scenario
else:
    from clustering import cluster_requests
    from schemas import OptimizeRequest, OptimizeResponse
    from simulation import get_scenario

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
    
    # 1. FAKE PASSENGER REQUESTS (We will connect real requests later)
    fake_requests = [
        {"lat": 12.9141, "lon": 77.5018}, # Pattanagere area
        {"lat": 12.9142, "lon": 77.5019},
        {"lat": 12.9080, "lon": 77.5102}, # Kengeri area
        {"lat": 12.9081, "lon": 77.5103},
        {"lat": 12.9200, "lon": 77.4900}  # Far away
    ]
    
    # 2. RUN DBSCAN CLUSTERING
    clusters = cluster_requests(fake_requests)
    
    # 3. MOCK ROUTES (We will replace this with OR-Tools next)
    mock_routes = [
        {
            "shuttle_id": "s_1",
            "stops": [[12.9141, 77.5018], [12.9080, 77.5102]],
            "load": 4,
            "distance_km": 4.2
        }
    ]
    
    return {
        "scenario": req.scenario,
        "clusters": clusters,
        "routes": mock_routes,
        "summary": {
            "shuttles_used": 1, 
            "total_passengers": len(fake_requests),
            "traffic_multiplier": config["traffic_multiplier"]
        }
    }
