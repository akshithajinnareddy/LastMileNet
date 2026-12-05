
"""Geospatial passenger destination clustering using DBSCAN."""

import numpy as np
from sklearn.cluster import DBSCAN

EARTH_RADIUS_KM = 6371.0088


def cluster_passengers(
    passengers,
    eps_km=0.5,
    min_samples=2,
):
    """
    Group passengers travelling to nearby destinations.

    Each passenger must contain:
        passenger_id
        latitude
        longitude

    Isolated passengers receive cluster_id = -1.
    """

    try:
        eps_km = float(eps_km)
    except (TypeError, ValueError) as error:
        raise ValueError("eps_km must be a finite number greater than zero") from error
    if not np.isfinite(eps_km) or eps_km <= 0:
        raise ValueError("eps_km must be a finite number greater than zero")

    if not isinstance(min_samples, (int, np.integer)) or isinstance(min_samples, bool) or min_samples < 1:
        raise ValueError("min_samples must be at least 1")

    if passengers is None:
        raise ValueError("passengers must be a sequence")
    passengers = list(passengers)
    if not passengers:
        return {
            "passengers": [],
            "cluster_summaries": [],
            "noise_passenger_ids": [],
        }

    passenger_ids = []
    coordinates = []

    seen_ids = set()
    for passenger in passengers:
        if not hasattr(passenger, "get"):
            raise ValueError("Each passenger must be a mapping")
        passenger_id = passenger.get("passenger_id")
        latitude = passenger.get("latitude")
        longitude = passenger.get("longitude")

        if passenger_id is None or not str(passenger_id).strip():
            raise ValueError("Every passenger needs a non-empty passenger_id")
        passenger_id = str(passenger_id).strip()
        if passenger_id in seen_ids:
            raise ValueError(f"Duplicate passenger_id: {passenger_id}")
        seen_ids.add(passenger_id)

        if latitude is None or longitude is None:
            raise ValueError("Every passenger needs coordinates")

        try:
            latitude = float(latitude)
            longitude = float(longitude)
        except (TypeError, ValueError) as error:
            raise ValueError("Coordinates must be finite numbers") from error
        if not np.isfinite(latitude) or not np.isfinite(longitude):
            raise ValueError("Coordinates must be finite")

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude")

        passenger_ids.append(passenger_id)
        coordinates.append([latitude, longitude])

    coordinates = np.asarray(coordinates, dtype=float)
    coordinates_rad = np.radians(coordinates)

    model = DBSCAN(
        eps=eps_km / EARTH_RADIUS_KM,
        min_samples=min_samples,
        metric="haversine",
        algorithm="ball_tree",
    )

    labels = model.fit_predict(coordinates_rad)

    result_passengers = []
    cluster_summaries = []
    noise_passenger_ids = []

    for index, label in enumerate(labels):
        label = int(label)

        result_passengers.append({
            "passenger_id": passenger_ids[index],
            "latitude": float(coordinates[index][0]),
            "longitude": float(coordinates[index][1]),
            "cluster_id": label,
        })

        if label == -1:
            noise_passenger_ids.append(passenger_ids[index])

    for cluster_id in sorted(set(labels)):
        if cluster_id == -1:
            continue

        indices = np.where(labels == cluster_id)[0]

        cluster_latitudes = coordinates[indices, 0]
        cluster_longitudes = coordinates[indices, 1]

        cluster_summaries.append({
            "cluster_id": int(cluster_id),
            "passenger_count": int(len(indices)),
            "centroid": {
                "latitude": float(np.mean(cluster_latitudes)),
                "longitude": float(np.mean(cluster_longitudes)),
            },
            "is_noise": False,
            "passenger_ids": [
                passenger_ids[i] for i in indices
            ],
        })

    return {
        "passengers": result_passengers,
        "cluster_summaries": cluster_summaries,
        "noise_passenger_ids": noise_passenger_ids,
    }


def optimizer_clusters_from_result(requests: list[dict], result: dict) -> list[dict]:
    """Convert a DBSCAN response into the cluster shape consumed by routing."""
    clusters = [
        {
            "cluster_id": summary["cluster_id"],
            "center": [summary["centroid"]["latitude"], summary["centroid"]["longitude"]],
            "passengers": summary["passenger_count"],
        }
        for summary in result["cluster_summaries"]
    ]
    noise = {
        passenger["passenger_id"]: passenger
        for passenger in result["passengers"]
        if passenger["cluster_id"] == -1
    }
    request_by_id = {str(request["passenger_id"]): request for request in requests}
    clusters.extend(
        {
            "cluster_id": -1,
            "center": [request_by_id[passenger_id]["lat"], request_by_id[passenger_id]["lon"]],
            "passengers": 1,
        }
        for passenger_id in noise
    )
    return clusters


def cluster_requests(requests: list[dict]) -> list[dict]:
    """Adapt legacy ``lat``/``lon`` requests through Haversine DBSCAN."""
    result = cluster_passengers(
        [
            {
                "passenger_id": request["passenger_id"],
                "latitude": request["lat"],
                "longitude": request["lon"],
            }
            for request in requests
        ],
        eps_km=0.5,
        min_samples=2,
    )
    return optimizer_clusters_from_result(requests, result)
