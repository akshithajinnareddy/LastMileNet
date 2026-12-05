"""Deterministic synthetic passengers for developing the shuttle simulator."""

import json
from dataclasses import asdict
from random import Random

from backend.optimizer import Passenger

DEMO_DEPOT = (12.9197, 77.4992)
CLUSTER_CENTERS = ((12.925, 77.500), (12.935, 77.510), (12.911, 77.487))


def generate_passengers(count: int = 60, seed: int = 42) -> list[Passenger]:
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


if __name__ == "__main__":
    from backend.simulation import SimulationConfig, simulate

    passengers = generate_passengers()
    config = SimulationConfig(depot=DEMO_DEPOT)
    fixed = simulate(passengers, config, "fixed")
    dynamic = simulate(passengers, config, "dynamic")
    print(json.dumps({"fixed": asdict(fixed.metrics), "dynamic": asdict(dynamic.metrics)}, indent=2))
