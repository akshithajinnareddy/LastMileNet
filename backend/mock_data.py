"""Deterministic synthetic passengers for developing the shuttle simulator."""
from random import Random

# We define the depot and 3 cluster centers around Pattanagere/Kengeri
DEMO_DEPOT = (12.9197, 77.4992)
CLUSTER_CENTERS = (
    (12.9197, 77.4992), # Pattanagere
    (12.9080, 77.5102), # Kengeri Metro
    (12.9250, 77.5050)  # Mid-point
)

def generate_mock_requests(count: int = 60, seed: int = 42) -> list[dict]:
    """Generates a list of dictionaries that match our Pydantic PassengerRequest schema."""
    rng = Random(seed)
    requests = []
    
    for i in range(1, count + 1):
        # Pick one of the 3 clusters randomly
        cluster_id = rng.randrange(len(CLUSTER_CENTERS))
        lat, lon = CLUSTER_CENTERS[cluster_id]
        
        # Add a tiny bit of random noise so DBSCAN has points to group
        requests.append({
            "passenger_id": f"p_{i}",
            "lat": lat + rng.uniform(-0.002, 0.002),
            "lon": lon + rng.uniform(-0.002, 0.002),
            "destination": "Kengeri Metro"
        })
        
    return requests