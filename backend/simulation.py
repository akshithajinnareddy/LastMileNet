"""Simulate fixed or demand-driven departures from a single shuttle depot."""

from collections.abc import Iterable
from dataclasses import dataclass
from heapq import heappop, heappush
from math import inf, isfinite
from typing import Literal

if __package__:
    from . import optimizer
else:
    import optimizer


@dataclass(frozen=True)
class SimulationConfig:
    depot: optimizer.Coordinates
    duration_minutes: float = 60
    fleet_size: int = 6
    vehicle_capacity: int = 8
    fixed_interval_minutes: float = 10
    max_wait_minutes: float = 8
    speed_kmh: float = 25
    turnaround_minutes: float = 1

    def __post_init__(self) -> None:
        optimizer.validate_coordinates(self.depot)
        if self.fleet_size < 0 or self.vehicle_capacity < 1:
            raise ValueError("fleet_size must be non-negative and vehicle_capacity positive")
        for field in (
            "duration_minutes", "fixed_interval_minutes", "max_wait_minutes", "speed_kmh",
            "turnaround_minutes",
        ):
            value = getattr(self, field)
            if not isfinite(value) or value <= 0:
                raise ValueError(f"{field} must be finite and positive")


@dataclass(frozen=True)
class Trip:
    vehicle_id: str
    departure_time: float
    available_again_at: float
    capacity: int
    passengers: tuple[optimizer.Passenger, ...]
    route: optimizer.Route


@dataclass(frozen=True)
class SimulationMetrics:
    total_demand: int
    passengers_served: int
    passengers_unserved: int
    average_wait_minutes: float
    max_wait_minutes: float
    occupancy: float
    total_distance_km: float
    vehicles_used: int


@dataclass(frozen=True)
class SimulationResult:
    trips: tuple[Trip, ...]
    unserved_passengers: tuple[optimizer.Passenger, ...]
    metrics: SimulationMetrics


def simulate(
    passengers: Iterable[optimizer.Passenger],
    config: SimulationConfig,
    policy: Literal["fixed", "dynamic"],
) -> SimulationResult:
    """Count riders arriving by the horizon and mark them served when they board.

    Fixed dispatch offers one departure per interval, starting at minute zero.
    Dynamic dispatch uses any available shuttle once a load is ready or the oldest
    rider reaches the wait threshold. Trips may finish after the horizon.
    """
    if policy not in ("fixed", "dynamic"):
        raise ValueError("policy must be 'fixed' or 'dynamic'")
    arrivals = sorted(passengers, key=lambda passenger: passenger.arrival_time)
    if len({passenger.id for passenger in arrivals}) != len(arrivals):
        raise ValueError("passenger IDs must be unique")
    arrivals = [p for p in arrivals if p.arrival_time <= config.duration_minutes]

    fleet = [(0.0, number) for number in range(1, config.fleet_size + 1)]
    trips: list[Trip] = []
    waiting: list[optimizer.Passenger] = []
    next_arrival = 0
    fixed_slot = 0
    now = 0.0
    while fleet and now <= config.duration_minutes and (waiting or next_arrival < len(arrivals)):
        while next_arrival < len(arrivals) and arrivals[next_arrival].arrival_time <= now:
            waiting.append(arrivals[next_arrival])
            next_arrival += 1

        while waiting and fleet[0][0] <= now:
            if policy == "dynamic" and (
                len(waiting) < config.vehicle_capacity
                and now < waiting[0].arrival_time + config.max_wait_minutes
            ):
                break
            _, vehicle_number = heappop(fleet)
            boarded = optimizer.allocate_shuttle(waiting, config.vehicle_capacity)
            boarded_ids = {passenger.id for passenger in boarded}
            waiting = [passenger for passenger in waiting if passenger.id not in boarded_ids]
            route = optimizer.nearest_neighbour_route(config.depot, [p.coordinates for p in boarded])
            ready = now + route.distance_km / config.speed_kmh * 60 + config.turnaround_minutes
            heappush(fleet, (ready, vehicle_number))
            trips.append(Trip(
                vehicle_id=f"shuttle-{vehicle_number}",
                departure_time=now,
                available_again_at=ready,
                capacity=config.vehicle_capacity,
                passengers=boarded,
                route=route,
            ))
            if policy == "fixed":
                break

        if policy == "fixed":
            fixed_slot += 1
            now = fixed_slot * config.fixed_interval_minutes
        else:
            arrival_time = arrivals[next_arrival].arrival_time if next_arrival < len(arrivals) else inf
            next_dispatch = inf
            if waiting:
                if fleet[0][0] > now:
                    next_dispatch = fleet[0][0]
                else:
                    next_dispatch = waiting[0].arrival_time + config.max_wait_minutes
            now = min(arrival_time, next_dispatch)

    unserved = (*waiting, *arrivals[next_arrival:])
    return SimulationResult(tuple(trips), unserved, _calculate_metrics(trips, len(unserved)))


def _calculate_metrics(trips: list[Trip], unserved_count: int) -> SimulationMetrics:
    waits = [trip.departure_time - p.arrival_time for trip in trips for p in trip.passengers]
    seats = sum(trip.capacity for trip in trips)
    return SimulationMetrics(
        total_demand=len(waits) + unserved_count,
        passengers_served=len(waits),
        passengers_unserved=unserved_count,
        average_wait_minutes=sum(waits) / len(waits) if waits else 0.0,
        max_wait_minutes=max(waits, default=0.0),
        occupancy=len(waits) / seats if seats else 0.0,
        total_distance_km=sum((trip.route.distance_km for trip in trips), 0.0),
        vehicles_used=len({trip.vehicle_id for trip in trips}),
    )


SCENARIOS = {
    "normal":   {"traffic_multiplier": 1.0, "demand_multiplier": 1.0, "max_shuttles": 3},
    "peak":     {"traffic_multiplier": 1.3, "demand_multiplier": 1.5, "max_shuttles": 4},
    "rainfall": {"traffic_multiplier": 1.6, "demand_multiplier": 1.2, "max_shuttles": 2},
}


def get_scenario(name: str) -> dict:
    return SCENARIOS.get(name, SCENARIOS["normal"])
