# Simulation API Contract

The simulation endpoint is a shared interface for the frontend and backend. The endpoint implementation is not part of this scaffold yet. Models are mirrored in `backend/schemas.py`.

## Request

`POST /api/simulations`

Content type: `application/json`

```json
{
  "corridor": "Pattanagere-Kengeri",
  "simulation_duration_minutes": 60,
  "fleet_size": 5,
  "vehicle_capacity": 12,
  "demand_points": [
    {
      "stop_id": "pattanagere-metro",
      "latitude": 12.9197,
      "longitude": 77.4992,
      "expected_passengers": 18
    }
  ]
}
```

`corridor` is optional and defaults to `Pattanagere-Kengeri`. Duration defaults to 60 minutes and must be from 1 to 240; fleet size defaults to 5 and must be from 1 to 100; vehicle capacity defaults to 12 and must be from 1 to 100. At least one demand point is required. Coordinates use decimal latitude/longitude; passenger counts cannot be negative.

## Successful response

Status: `200 OK`

```json
{
  "simulation_id": "sim-001",
  "status": "completed",
  "created_at": "2026-12-05T10:30:00Z",
  "summary": {
    "total_demand": 18,
    "passengers_served": 18,
    "average_wait_minutes": 7.5,
    "vehicles_used": 2
  },
  "routes": [
    {
      "vehicle_id": "shuttle-1",
      "stop_ids": ["pattanagere-metro"],
      "coordinates": [
        {"latitude": 12.9197, "longitude": 77.4992}
      ],
      "passenger_count": 12
    }
  ]
}
```

The response contains a UTC ISO-8601 timestamp. Each route's coordinates are ordered along the planned route and can be drawn by the map. The summary describes the complete simulation, not an individual vehicle.

## Validation errors

Invalid request fields return FastAPI's standard `422 Unprocessable Entity` response, with a `detail` array identifying validation errors. The eventual implementation should keep this behavior unless frontend and backend contributors agree to update the contract together.