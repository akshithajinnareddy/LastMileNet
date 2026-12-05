"""Shuttle routing with greedy and OR-Tools solvers."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from math import asin, cos, isfinite, radians, sin, sqrt
from typing import Literal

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


def haversine_distance(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def create_distance_matrix(clusters):
    points = [c["center"] for c in clusters]
    matrix = []
    for i in range(len(points)):
        row = []
        for j in range(len(points)):
            dist = haversine_distance(points[i][0], points[i][1], points[j][0], points[j][1])
            row.append(int(dist * 1000)) # convert to meters
        matrix.append(row)
    return matrix


PlanStatus = Literal["completed", "partial", "infeasible", "solver_timeout", "solver_failed"]


@dataclass(frozen=True)
class RoutePlan:
    routes: list[dict]
    status: PlanStatus


def plan_routes(clusters, num_vehicles, capacity, traffic_multiplier, depot) -> RoutePlan:
    """Split demand into seat-limited vehicle loads, then order each route."""
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    total = sum(cluster["passengers"] for cluster in clusters)
    if not total:
        return RoutePlan([], "completed")
    if num_vehicles < 1 or capacity < 1:
        return RoutePlan([], "infeasible")

    # Node zero represents the station even if a demand point shares its location.
    nodes = [{"center": depot, "passengers": 0}]
    assignments = []
    assigned = 0
    available = num_vehicles * capacity
    for cluster in clusters:
        remaining = min(cluster["passengers"], available - assigned)
        while remaining:
            vehicle, occupied = divmod(assigned, capacity)
            load = min(remaining, capacity - occupied)
            nodes.append({**cluster, "passengers": load})
            assignments.append(vehicle)
            assigned += load
            remaining -= load

    vehicles_used = assignments[-1] + 1
    manager = pywrapcp.RoutingIndexManager(len(nodes), vehicles_used, 0)
    routing = pywrapcp.RoutingModel(manager)
    matrix = create_distance_matrix(nodes)

    def distance(start, end):
        return int(matrix[manager.IndexToNode(start)][manager.IndexToNode(end)] * traffic_multiplier)

    transit = routing.RegisterTransitCallback(distance)
    routing.SetArcCostEvaluatorOfAllVehicles(transit)
    demand = routing.RegisterUnaryTransitCallback(lambda index: nodes[manager.IndexToNode(index)]["passengers"])
    routing.AddDimensionWithVehicleCapacity(demand, 0, [capacity] * vehicles_used, True, "Capacity")
    for node, vehicle in enumerate(assignments, start=1):
        routing.VehicleVar(manager.NodeToIndex(node)).SetValue(vehicle)

    settings = pywrapcp.DefaultRoutingSearchParameters()
    settings.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    settings.time_limit.seconds = 5
    solution = routing.SolveWithParameters(settings)
    if solution is None:
        failure = routing.status()
        statuses = routing_enums_pb2.RoutingSearchStatus
        if failure == statuses.ROUTING_FAIL_TIMEOUT:
            return RoutePlan([], "solver_timeout")
        if failure == statuses.ROUTING_INFEASIBLE:
            return RoutePlan([], "infeasible")
        return RoutePlan([], "solver_failed")

    routes = []
    for vehicle in range(vehicles_used):
        index = routing.Start(vehicle)
        stops = []
        distance_meters = 0
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            if node:
                stops.append(nodes[node])
            next_index = solution.Value(routing.NextVar(index))
            distance_meters += routing.GetArcCostForVehicle(index, next_index, vehicle)
            index = next_index
        if stops:
            routes.append({
                "shuttle_id": f"s_{vehicle + 1}",
                "stops": [stop["center"] for stop in stops],
                "stop_ids": [str(stop["cluster_id"]) for stop in stops],
                "load": sum(stop["passengers"] for stop in stops),
                "distance_km": round(distance_meters / 1000, 2),
            })

    return RoutePlan(routes, "completed" if assigned == total else "partial")
