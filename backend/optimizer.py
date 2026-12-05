"""Shuttle routing with greedy and OR-Tools solvers."""

import math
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

def solve_routes(
    clusters,
    num_vehicles,
    capacity,
    traffic_multiplier,
    depot=(12.9197, 77.4992),
):
    if not clusters:
        return []
    if num_vehicles < 1 or capacity < 1:
        raise ValueError("num_vehicles and capacity must be positive")

    # OR-Tools treats each cluster as one visit. Split large passenger loads into
    # capacity-sized visits so a dense cluster remains feasible for multiple vans.
    cluster_visits = []
    for cluster in clusters:
        remaining = int(cluster["passengers"])
        while remaining > 0:
            load = min(capacity, remaining)
            cluster_visits.append({
                "cluster_id": cluster["cluster_id"],
                "center": cluster["center"],
                "passengers": load,
            })
            remaining -= load
    if not cluster_visits:
        return []

    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    route_nodes = [{"center": depot, "passengers": 0}, *cluster_visits]
    manager = pywrapcp.RoutingIndexManager(len(route_nodes), num_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    base_matrix = create_distance_matrix(route_nodes)

    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        raw_dist = base_matrix[from_node][to_node]
        return int(raw_dist * traffic_multiplier)

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # 3. Create demand callback for shuttle capacity constraints
    def demand_callback(from_index):
        from_node = manager.IndexToNode(from_index)
        return route_nodes[from_node]["passengers"]

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index, 0, [capacity] * num_vehicles, True, 'Capacity')

    # Permit unmet demand when the requested fleet has insufficient total seats;
    # a high penalty makes serving riders preferable to shortening the route.
    drop_penalty = 1_000_000_000
    for node in range(1, len(route_nodes)):
        routing.AddDisjunction([manager.NodeToIndex(node)], drop_penalty)

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)
    search_parameters.time_limit.seconds = 5

    # 5. Solve the routing problem
    solution = routing.SolveWithParameters(search_parameters)

    # 6. Format output
    routes = []
    if solution:
        for vehicle_id in range(num_vehicles):
            index = routing.Start(vehicle_id)
            vehicle_stops = []
            route_load = 0
            route_distance_meters = 0
            previous_index = index

            while not routing.IsEnd(index):
                node_index = manager.IndexToNode(index)
                vehicle_stops.append(route_nodes[node_index]["center"])
                route_load += route_nodes[node_index]["passengers"]

                previous_index = index
                index = solution.Value(routing.NextVar(index))
                route_distance_meters += routing.GetArcCostForVehicle(previous_index, index, vehicle_id)

            if route_load > 0:
                vehicle_stops.append(depot)
                routes.append({
                    "shuttle_id": f"s_{vehicle_id + 1}",
                    "stops": vehicle_stops,
                    "load": route_load,
                    "distance_km": round(route_distance_meters / 1000.0, 2)
                })
    return routes
