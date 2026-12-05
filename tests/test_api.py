import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.main import app


def test_health_check() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("fleet, served, status", [(5, 60, "completed"), (3, 36, "partial")])
@pytest.mark.parametrize("original_demand", [False, True])
def test_optimize_splits_clusters_and_respects_requested_fleet(fleet, served, status, original_demand, monkeypatch):
    if original_demand:
        passengers = [{"lat": 12.9197, "lon": 77.4992}] * 45 + [{"lat": 12.9084, "lon": 77.4764}] * 15
        monkeypatch.setattr(main, "generate_mock_requests", lambda count: passengers)
    response = TestClient(app).post("/optimize", json={
        "scenario": "normal", "max_shuttles": fleet, "shuttle_capacity": 12,
    })

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == status
    assert len(result["routes"]) == result["summary"]["shuttles_used"] == fleet
    assert [route["load"] for route in result["routes"]] == [12] * fleet
    assert result["summary"]["passengers_served"] == served
    assert result["summary"]["passengers_unserved"] == 60 - served
    assert result["summary"]["served"] == served
    assert result["summary"]["unserved"] == 60 - served
    assert result["summary"]["total_passengers"] == 60
    assert sum(cluster["passengers"] for cluster in result["clusters"]) == 60
    if original_demand:
        assert sorted(cluster["passengers"] for cluster in result["clusters"]) == [15, 45]


def test_dashboard_routes_start_and_finish_at_selected_metro():
    depot = {"latitude": 12.9084, "longitude": 77.4764}
    response = TestClient(app).post("/api/simulations", json={
        "station": "kengeri-metro", "fleet_size": 2, "vehicle_capacity": 12,
        "demand_points": [{"stop_id": "at-depot", **depot, "expected_passengers": 15}],
    })

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "completed"
    assert result["summary"]["passengers_served"] == 15
    assert result["summary"]["passengers_unserved"] == 0
    assert result["summary"]["average_wait_minutes"] is None
    assert [route["passenger_count"] for route in result["routes"]] == [12, 3]
    assert all(route["stop_ids"] == ["at-depot"] for route in result["routes"])
    assert all(route["coordinates"][0] == route["coordinates"][-1] == depot for route in result["routes"])


def test_invalid_fleet_parameters_and_station_are_rejected():
    client = TestClient(app)
    for payload in ({"max_shuttles": 0}, {"shuttle_capacity": -1}, {"station": "unknown"}):
        assert client.post("/optimize", json=payload).status_code == 422


def test_scenario_only_simulation_request_uses_clustered_demand():
    response = TestClient(app).post("/api/simulations", json={
        "scenario": "normal", "max_shuttles": 3, "shuttle_capacity": 12,
    })

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "partial"
    assert result["summary"]["total_demand"] == 60
    assert result["summary"]["passengers_served"] == 36
    assert result["summary"]["passengers_unserved"] == 24
    assert [route["passenger_count"] for route in result["routes"]] == [12, 12, 12]
    assert all(route["stop_ids"] for route in result["routes"])


def test_invalid_dashboard_demand_is_not_accepted_as_a_scenario_request():
    response = TestClient(app).post("/api/simulations", json={"demand_points": []})

    assert response.status_code == 422


def test_solver_timeout_reports_every_passenger_as_unserved(monkeypatch):
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    monkeypatch.setattr(pywrapcp.RoutingModel, "SolveWithParameters", lambda *args: None)
    monkeypatch.setattr(pywrapcp.RoutingModel, "status", lambda self: (
        routing_enums_pb2.RoutingSearchStatus.ROUTING_FAIL_TIMEOUT
    ))
    response = TestClient(app).post("/optimize", json={"max_shuttles": 5, "shuttle_capacity": 12})

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "solver_timeout"
    assert result["routes"] == []
    assert result["summary"]["passengers_served"] == result["summary"]["shuttles_used"] == 0
    assert result["summary"]["passengers_unserved"] == 60
