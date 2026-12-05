"""Shared API request and response models."""

from datetime import datetime

from pydantic import BaseModel, Field


class Coordinate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class DemandPoint(Coordinate):
    stop_id: str
    expected_passengers: int = Field(ge=0)


class SimulationRequest(BaseModel):
    corridor: str = "Pattanagere-Kengeri"
    simulation_duration_minutes: int = Field(default=60, ge=1, le=240)
    fleet_size: int = Field(default=5, ge=1, le=100)
    vehicle_capacity: int = Field(default=12, ge=1, le=100)
    demand_points: list[DemandPoint] = Field(min_length=1)


class SimulationSummary(BaseModel):
    total_demand: int = Field(ge=0)
    passengers_served: int = Field(ge=0)
    average_wait_minutes: float = Field(ge=0)
    vehicles_used: int = Field(ge=0)


class VehicleRoute(BaseModel):
    vehicle_id: str
    stop_ids: list[str]
    coordinates: list[Coordinate]
    passenger_count: int = Field(ge=0)


class SimulationResponse(BaseModel):
    simulation_id: str
    status: str
    created_at: datetime
    summary: SimulationSummary
    routes: list[VehicleRoute]