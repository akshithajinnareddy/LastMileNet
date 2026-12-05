from pydantic import BaseModel, Field
from typing import List, Optional

class PassengerRequest(BaseModel):
    passenger_id: str
    lat: float
    lon: float
    destination: str

class OptimizeRequest(BaseModel):
    scenario: str = "normal"
    max_shuttles: int = Field(default=3, ge=1, le=100)
    shuttle_capacity: int = Field(default=6, ge=1, le=100)
    hour_of_day: float = Field(default=8.5, ge=0, lt=24)
    day_of_week: int = Field(default=0, ge=0, le=6)
    rainfall_intensity: float = Field(default=0, ge=0)
    recent_passenger_demand: float = Field(default=0, ge=0)
    expected_metro_arrivals: int = Field(default=0, ge=0)

class Cluster(BaseModel):
    cluster_id: int
    center: List[float]
    passengers: int

class Route(BaseModel):
    shuttle_id: str
    stops: List[List[float]]
    load: int
    distance_km: float

class OptimizeResponse(BaseModel):
    scenario: str
    clusters: List[Cluster]
    routes: List[Route]
    summary: dict


class DemandPoint(BaseModel):
    stop_id: str = Field(min_length=1)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    expected_passengers: int = Field(ge=0)


class SimulationRequest(BaseModel):
    corridor: str = "Pattanagere-Kengeri"
    simulation_duration_minutes: int = Field(default=60, ge=1, le=240)
    fleet_size: int = Field(default=5, ge=1, le=100)
    vehicle_capacity: int = Field(default=12, ge=1, le=100)
    demand_points: List[DemandPoint] = Field(min_length=1)
    hour_of_day: float = Field(default=8.5, ge=0, lt=24)
    day_of_week: int = Field(default=0, ge=0, le=6)
    rainfall_intensity: float = Field(default=0, ge=0)
    depot_latitude: float | None = Field(default=None, ge=-90, le=90)
    depot_longitude: float | None = Field(default=None, ge=-180, le=180)
