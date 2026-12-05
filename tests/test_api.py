from fastapi.testclient import TestClient

from backend import main


def test_health_check() -> None:
    response = TestClient(main.app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_optimize_runs_forecast_dbscan_and_route_solver(monkeypatch) -> None:
    calls = {"forecast": 0, "cluster": 0, "routing": 0}
    real_forecast = main.predict_next_15_min
    real_cluster = main.cluster_passengers
    real_solve_routes = main.solve_routes

    def observe_forecast(*args, **kwargs):
        calls["forecast"] += 1
        return real_forecast(*args, **kwargs)

    def observe_cluster(*args, **kwargs):
        calls["cluster"] += 1
        return real_cluster(*args, **kwargs)

    def observe_routing(*args, **kwargs):
        calls["routing"] += 1
        return real_solve_routes(*args, **kwargs)

    monkeypatch.setattr(main, "predict_next_15_min", observe_forecast)
    monkeypatch.setattr(main, "cluster_passengers", observe_cluster)
    monkeypatch.setattr(main, "solve_routes", observe_routing)

    response = TestClient(main.app).post(
        "/optimize",
        json={"scenario": "normal", "max_shuttles": 3, "shuttle_capacity": 60},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    summary = body["summary"]
    assert calls == {"forecast": 1, "cluster": 1, "routing": 1}
    assert summary["data_label"].startswith("SYNTHETIC")
    assert summary["total_passengers"] == summary["predicted_demand"]
    assert summary["predicted_demand"] == round(
        summary["forecast"]["estimated_feeder_demand_next_15_min"]
    )
    assert body["clusters"]
    assert sum(cluster["passengers"] for cluster in body["clusters"]) == summary["total_passengers"]
    assert body["routes"]
    assert sum(route["load"] for route in body["routes"]) == summary["total_passengers"]
