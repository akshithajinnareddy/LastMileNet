from pydantic import BaseModel
from typing import List, Optional

class PassengerRequest(BaseModel):
    passenger_id: str
    lat: float
    lon: float
    destination: str

class OptimizeRequest(BaseModel):
    scenario: str = "normal"
    max_shuttles: int = 3
    shuttle_capacity: int = 6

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
    clusters: list[Cluster]
    routes: list[Route]
    summary: dict  # dict allows us to add served/unserved without strict typing