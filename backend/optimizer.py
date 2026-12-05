"""Greedy seat allocation and nearest-neighbour shuttle routing."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import asin, cos, isfinite, radians, sin, sqrt

Coordinates = tuple[float, float]


def validate_coordinates(coordinates: Coordinates) -> None:
    latitude, longitude = coordinates
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("coordinates must be valid latitude and longitude in degrees")


@dataclass(frozen=True)
class Passenger:
    id: int | str
    latitude: float
    longitude: float
    cluster_id: int
    arrival_time: float

    def __post_init__(self) -> None:
        validate_coordinates(self.coordinates)
        if not isfinite(self.arrival_time) or self.arrival_time < 0:
            raise ValueError("arrival_time must be finite and non-negative")

    @property
    def coordinates(self) -> Coordinates:
        return self.latitude, self.longitude


@dataclass(frozen=True)
class Route:
    coordinates: tuple[Coordinates, ...]
    distance_km: float


def allocate_shuttle(waiting: Sequence[Passenger], capacity: int) -> tuple[Passenger, ...]:
    """Board the oldest rider, favor their cluster, then fill any remaining seats.

    The waiting sequence is in arrival order, with input order breaking ties.
    """
    if capacity < 1:
        raise ValueError("capacity must be positive")
    if not waiting:
        return ()
    cluster_id = waiting[0].cluster_id
    prioritized = sorted(waiting, key=lambda passenger: passenger.cluster_id != cluster_id)
    return tuple(prioritized[:capacity])


def haversine_km(start: Coordinates, end: Coordinates) -> float:
    """Return great-circle distance in kilometers for decimal-degree coordinates."""
    latitude, longitude = map(radians, start)
    end_latitude, end_longitude = map(radians, end)
    a = sin((end_latitude - latitude) / 2) ** 2 + (
        cos(latitude) * cos(end_latitude) * sin((end_longitude - longitude) / 2) ** 2
    )
    return 2 * 6371.0088 * asin(sqrt(min(1.0, a)))


def nearest_neighbour_route(depot: Coordinates, destinations: Sequence[Coordinates]) -> Route:
    """Visit each distinct destination, then return to the depot."""
    remaining = set(destinations)
    remaining.discard(depot)
    current = depot
    coordinates = [depot]
    distance_km = 0.0
    while remaining:
        distance, stop = min((haversine_km(current, stop), stop) for stop in remaining)
        remaining.remove(stop)
        coordinates.append(stop)
        distance_km += distance
        current = stop

    if len(coordinates) > 1:
        coordinates.append(depot)
        distance_km += haversine_km(current, depot)
    return Route(tuple(coordinates), distance_km)
