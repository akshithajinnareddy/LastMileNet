"""Deterministic synthetic passengers for developing the shuttle simulator."""
from random import Random

if __package__:
    from .optimizer import Passenger
else:
    from optimizer import Passenger

DEMO_DEPOT = (12.9197, 77.4992)
CLUSTER_CENTERS = ((12.925, 77.500), (12.935, 77.510), (12.911, 77.487))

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


DISPATCH_CENTERS = ((12.925, 77.500), (12.935, 77.510), (12.911, 77.487))


def generate_passengers(count: int = 60, seed: int = 42) -> list[Passenger]:
    if count < 0:
        raise ValueError("count must be non-negative")
    rng = Random(seed)
    passengers = []
    for passenger_id in range(1, count + 1):
        cluster_id = rng.randrange(len(DISPATCH_CENTERS))
        latitude, longitude = DISPATCH_CENTERS[cluster_id]
        passengers.append(Passenger(
            id=passenger_id,
            latitude=latitude + rng.uniform(-0.002, 0.002),
            longitude=longitude + rng.uniform(-0.002, 0.002),
            cluster_id=cluster_id,
            arrival_time=rng.randrange(50),
        ))
    return passengers
