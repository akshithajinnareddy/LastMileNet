from pydantic import BaseModel
from typing import List, Optional

class OptimizeRequest(BaseModel):
    scenario: str = "normal"
    max_shuttles: int = 5
    shuttle_capacity: int = 20

class OptimizeResponse(BaseModel):
    scenario: str
    clusters: list
    routes: list
    summary: dict