"""Build the offline shuttle replay from the current Python simulator."""

import argparse
import json
from dataclasses import asdict
from itertools import accumulate, pairwise
from pathlib import Path

from backend.mock_data import DEMO_DEPOT, generate_metro_burst, generate_passengers
from backend.optimizer import haversine_km
from backend.simulation import SimulationConfig, simulate

DEMO_DIR = Path(__file__).resolve().parents[1] / "demo"


def write_replay(output: Path) -> None:
    config = SimulationConfig(depot=DEMO_DEPOT)
    scenarios = {}
    for key, passengers in (("baseline", generate_passengers()), ("metro", generate_metro_burst())):
        policies = {}
        for policy in ("fixed", "dynamic"):
            result = simulate(passengers, config, policy)
            trips = []
            for trip in result.trips:
                legs = (haversine_km(start, end) * 60 / config.speed_kmh
                        for start, end in pairwise(trip.route.coordinates))
                trips.append({
                    "minute": trip.departure_time,
                    "vehicle": trip.vehicle_id.removeprefix("shuttle-"),
                    "riders": len(trip.passengers),
                    "stop_times": list(accumulate(legs, initial=0)),
                })
            policies[policy] = {"trips": trips, "metrics": asdict(result.metrics)}
        scenarios[key] = {"arrivals": [p.arrival_time for p in passengers], "policies": policies}

    data = {"config": asdict(config), "scenarios": scenarios}
    template = (DEMO_DIR / "replay.html").read_text(encoding="utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template.replace("__SIMULATION_DATA__", json.dumps(data)), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEMO_DIR / "shuttle-dispatch.html")
    args = parser.parse_args()
    write_replay(args.output)
    print(args.output.resolve())
