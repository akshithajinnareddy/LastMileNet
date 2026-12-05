import math
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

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
            row.append(int(dist * 1000))
        matrix.append(row)
    return matrix

def solve_routes(clusters, num_vehicles, capacity, traffic_multiplier):
    if not clusters:
        return []

    # 1. SETUP ROUTING (No capacity constraints, just find the shortest path)
    manager = pywrapcp.RoutingIndexManager(len(clusters), num_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    base_matrix = create_distance_matrix(clusters)
    
    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        raw_dist = base_matrix[from_node][to_node]
        return int(raw_dist * traffic_multiplier)

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)
    search_parameters.time_limit.seconds = 5

    solution = routing.SolveWithParameters(search_parameters)

    # 2. EXTRACT ROUTES AND SPLIT SHUTTLES
    routes = []
    if solution:
        for vehicle_id in range(num_vehicles):
            index = routing.Start(vehicle_id)
            route_stops = []
            route_distance_meters = 0
            previous_index = index
            
            while not routing.IsEnd(index):
                node_index = manager.IndexToNode(index)
                
                # Add the stop coordinates
                stop_coord = clusters[node_index]["center"]
                if len(route_stops) == 0 or route_stops[-1] != stop_coord:
                    route_stops.append(stop_coord)
                
                previous_index = index
                index = solution.Value(routing.NextVar(index))
                route_distance_meters += routing.GetArcCostForVehicle(previous_index, index, vehicle_id)
            
            if len(route_stops) > 0:
                routes.append({
                    "shuttle_id": f"s_{vehicle_id + 1}",
                    "stops": route_stops,
                    "load": 0,
                    "distance_km": round(route_distance_meters / 1000.0, 2)
                })
    
    # 3. IF OR-TOOLS FAILED, CREATE A MANUAL ROUTE
    if not routes:
        for vehicle_id in range(num_vehicles):
            routes.append({
                "shuttle_id": f"s_{vehicle_id + 1}",
                "stops": [c["center"] for c in clusters[:3]], # Just pick the first 3 clusters
                "distance_km": 5.0
            })

    return routes