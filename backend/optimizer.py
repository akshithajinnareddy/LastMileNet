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
            row.append(int(dist * 1000)) # convert to meters
        matrix.append(row)
    return matrix

def solve_routes(clusters, num_vehicles, capacity, traffic_multiplier):
    if not clusters:
        return []

    # 1. Setup the routing index manager (Depot is the first cluster)
    depot = 0 
    manager = pywrapcp.RoutingIndexManager(len(clusters), num_vehicles, depot)
    routing = pywrapcp.RoutingModel(manager)

    # Calculate the base distance matrix once
    base_matrix = create_distance_matrix(clusters)
    
    # 2. Create distance callback and apply traffic multiplier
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
        return clusters[from_node]["passengers"]

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index, 0, [capacity] * num_vehicles, True, 'Capacity')

    # --- CRITICAL FIX ---
    # Allow dropping nodes with a high penalty so the solver always returns a route
    # instead of returning [] if the demand is slightly too high.
    for node in range(1, len(clusters)):
        routing.AddDisjunction([manager.NodeToIndex(node)], 100000) 

    # 4. Set search parameters
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)
    search_parameters.time_limit.seconds = 5 # Prevent hanging

    # 5. Solve the routing problem
    solution = routing.SolveWithParameters(search_parameters)

    # 6. Format output
    routes = []
    if solution:
        for vehicle_id in range(num_vehicles):
            index = routing.Start(vehicle_id)
            route_stops = []
            route_load = 0
            route_distance_meters = 0
            previous_index = index
            
            while not routing.IsEnd(index):
                node_index = manager.IndexToNode(index)
                # Only add the stop if it's not the depot (index 0)
                if node_index != 0:
                    route_stops.append(clusters[node_index]["center"])
                    route_load += clusters[node_index]["passengers"]
                
                previous_index = index
                index = solution.Value(routing.NextVar(index))
                route_distance_meters += routing.GetArcCostForVehicle(previous_index, index, vehicle_id)
            
            # Only add route if the vehicle actually visits stops
            if len(route_stops) > 0:
                routes.append({
                    "shuttle_id": f"s_{vehicle_id + 1}",
                    "stops": route_stops,
                    "load": route_load,
                    "distance_km": round(route_distance_meters / 1000.0, 2)
                })
    return routes