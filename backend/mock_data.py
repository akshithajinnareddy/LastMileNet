"""Deterministic sample request and passenger data for development and tests."""

import json
from dataclasses import asdict
from random import Random

if __package__:
    from .optimizer import Passenger
else:  # Support direct execution from the backend directory.
    from optimizer import Passenger


DEMO_DEPOT = (12.9197, 77.4992)
CLUSTER_CENTERS = ((12.925, 77.500), (12.935, 77.510), (12.911, 77.487))
REQUEST_CENTERS = (
    (12.9197, 77.4992),  # Pattanagere
    (12.9080, 77.5102),  # Kengeri Metro
    (12.9250, 77.5050),  # Midpoint
)


def generate_passengers(count: int = 60, seed: int = 42) -> list[Passenger]:
    """Generate stable typed passenger records for simulation and optimization."""
    if count < 0:
        raise ValueError("count must be non-negative")

    rng = Random(seed)
    passengers = []
    for passenger_id in range(1, count + 1):
        cluster_id = rng.randrange(len(CLUSTER_CENTERS))
        latitude, longitude = CLUSTER_CENTERS[cluster_id]
        passengers.append(Passenger(
            id=passenger_id,
            latitude=latitude + rng.uniform(-0.002, 0.002),
            longitude=longitude + rng.uniform(-0.002, 0.002),
            cluster_id=cluster_id,
            arrival_time=rng.randrange(50),
        ))
    return passengers


def generate_mock_requests(count: int = 60, seed: int = 42) -> list[dict]:
    """Generate synthetic requests around predetermined corridor locations."""
    if count < 0:
        raise ValueError("count must be non-negative")

    rng = Random(seed)
    requests = []
    for passenger_number in range(1, count + 1):
        cluster_id = rng.randrange(len(REQUEST_CENTERS))
        latitude, longitude = REQUEST_CENTERS[cluster_id]
        requests.append({
            "passenger_id": f"p_{passenger_number}",
            "lat": latitude + rng.uniform(-0.002, 0.002),
            "lon": longitude + rng.uniform(-0.002, 0.002),
            "destination": "Kengeri Metro",
            "arrival_time": rng.uniform(0, 60),
        })
    return requests


def generate_requests(
    count: int,
    demand_points: list[dict] | None = None,
    seed: int = 42,
    duration_minutes: int = 60,
) -> list[dict]:
    """Create synthetic passenger requests, optionally weighted to supplied stops."""
    if count < 0:
        raise ValueError("count must be non-negative")
    if not demand_points:
        return generate_mock_requests(count=count, seed=seed)

    rng = Random(seed)
    weights = [max(0, int(point["expected_passengers"])) for point in demand_points]
    if not any(weights):
        weights = [1] * len(demand_points)

    requests = []
    for passenger_number in range(1, count + 1):
        point = rng.choices(demand_points, weights=weights, k=1)[0]
        requests.append({
            "passenger_id": f"p_{passenger_number}",
            "lat": float(point["latitude"]) + rng.uniform(-0.0004, 0.0004),
            "lon": float(point["longitude"]) + rng.uniform(-0.0004, 0.0004),
            "destination": point["stop_id"],
            "arrival_time": rng.uniform(0, duration_minutes),
        })
    return requests


if __name__ == "__main__":
    if __package__:
        from .simulation import SimulationConfig, simulate
    else:
        from simulation import SimulationConfig, simulate

    sample_passengers = generate_passengers()
    config = SimulationConfig(depot=DEMO_DEPOT)
    fixed = simulate(sample_passengers, config, "fixed")
    dynamic = simulate(sample_passengers, config, "dynamic")
    print(json.dumps({
        "fixed": asdict(fixed.metrics),
        "dynamic": asdict(dynamic.metrics),
    }, indent=2))
