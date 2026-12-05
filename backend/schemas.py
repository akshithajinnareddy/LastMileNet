from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field

Station = Literal["pattanagere-metro", "kengeri-metro"]
Status = Literal["completed", "partial", "infeasible", "solver_timeout", "solver_failed"]
STATION_COORDINATES = {
    "pattanagere-metro": (12.9197, 77.4992),
    "kengeri-metro": (12.9084, 77.4764),
}

class PassengerRequest(BaseModel):
    passenger_id: str
    lat: float
    lon: float
    destination: str

class OptimizeRequest(BaseModel):
    scenario: str = "normal"
    station: Station = "pattanagere-metro"
    max_shuttles: int | None = Field(default=None, ge=1, le=100)
    shuttle_capacity: int = Field(default=6, ge=1, le=100)

class Cluster(BaseModel):
    cluster_id: int
    center: List[float]
    passengers: int

class Route(BaseModel):
    shuttle_id: str
    stops: List[List[float]]
    load: int
    distance_km: float

class OptimizeSummary(BaseModel):
    shuttles_used: int
    total_passengers: int
    passengers_served: int
    passengers_unserved: int
    served: int
    unserved: int
    traffic_multiplier: float


class OptimizeResponse(BaseModel):
    scenario: str
    clusters: List[Cluster]
    routes: List[Route]
    status: Status
    summary: OptimizeSummary


class Coordinate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class DemandPoint(Coordinate):
    stop_id: str
    expected_passengers: int = Field(ge=0)


class SimulationRequest(BaseModel):
    corridor: str = "Pattanagere-Kengeri"
    station: Station = "pattanagere-metro"
    simulation_duration_minutes: int = Field(default=60, ge=1, le=240)
    fleet_size: int = Field(default=5, ge=1, le=100)
    vehicle_capacity: int = Field(default=12, ge=1, le=100)
    demand_points: list[DemandPoint] = Field(min_length=1, max_length=100)


class LegacySimulationRequest(OptimizeRequest):
    model_config = ConfigDict(extra="forbid")
    shuttle_capacity: int = Field(default=20, ge=1, le=100)


class SimulationSummary(BaseModel):
    total_demand: int
    passengers_served: int
    passengers_unserved: int
    average_wait_minutes: float | None = None
    vehicles_used: int


class VehicleRoute(BaseModel):
    vehicle_id: str
    stop_ids: list[str]
    coordinates: list[Coordinate]
    passenger_count: int


class SimulationResponse(BaseModel):
    simulation_id: str
    status: Status
    created_at: datetime
    summary: SimulationSummary
    routes: list[VehicleRoute]
