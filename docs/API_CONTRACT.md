# Simulation API Contract

The simulation endpoint is a shared interface for the frontend and backend. Models are in `backend/schemas.py`.

## Request

`POST /api/simulations`

Content type: `application/json`

```json
{
  "corridor": "Pattanagere-Kengeri",
  "station": "pattanagere-metro",
  "simulation_duration_minutes": 60,
  "fleet_size": 1,
  "vehicle_capacity": 12,
  "demand_points": [
    {
      "stop_id": "rv-college",
      "latitude": 12.9251,
      "longitude": 77.4964,
      "expected_passengers": 18
    }
  ]
}
```

`corridor` is optional and defaults to `Pattanagere-Kengeri`. `station` selects `pattanagere-metro` (the default) or `kengeri-metro` as the zero-demand depot. Duration defaults to 60 minutes and accepts 1–240. Fleet size defaults to 5 and capacity defaults to 12. Each accepts 1–100. Provide 1–100 demand points using decimal coordinates and nonnegative passenger counts.

## Successful response

Status: `200 OK`

```json
{
  "simulation_id": "sim-001",
  "status": "partial",
  "created_at": "2026-12-05T10:30:00Z",
  "summary": {
    "total_demand": 18,
    "passengers_served": 12,
    "passengers_unserved": 6,
    "average_wait_minutes": null,
    "vehicles_used": 1
  },
  "routes": [
    {
      "vehicle_id": "shuttle-1",
      "stop_ids": ["rv-college"],
      "coordinates": [
        {"latitude": 12.9197, "longitude": 77.4992},
        {"latitude": 12.9251, "longitude": 77.4964},
        {"latitude": 12.9197, "longitude": 77.4992}
      ],
      "passenger_count": 12
    }
  ]
}
```

The response contains a UTC timestamp. Routes start and end at the selected station. Demand can be split across shuttles, and limited seats are filled in input order. The endpoint plans one trip per used shuttle from aggregate demand, so `average_wait_minutes` is `null` because the inputs have no passenger arrival times.

Status is `completed` when all demand is allocated and `partial` when some riders exceed fleet capacity. The API reports `infeasible`, `solver_timeout`, or `solver_failed` when it cannot produce a plan. `passengers_served` counts assigned riders. Served plus unserved always equals total demand.

`POST /optimize` accepts `station`, `max_shuttles`, and `shuttle_capacity`. If `max_shuttles` is omitted, the scenario's fleet default applies. This endpoint uses the mock passenger generator and DBSCAN, and the summary exposes both `served`/`unserved` and `passengers_served`/`passengers_unserved` with matching counts.

`POST /api/simulations` also accepts the scenario-based fields used by older clients. This form uses the same mock passenger generator and DBSCAN as `/optimize`, with a default shuttle capacity of 20.

## Validation errors

Invalid request fields return FastAPI's standard `422 Unprocessable Entity` response, with a `detail` array identifying validation errors.
