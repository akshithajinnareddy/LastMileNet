import numpy as np
from sklearn.cluster import DBSCAN

def local_dbscan_cluster(requests: list[dict]) -> list[dict]:
    if not requests:
        return []
    coords = np.array([[r["lat"], r["lon"]] for r in requests])
    db = DBSCAN(eps=0.005, min_samples=1).fit(coords)
    labels = db.labels_
    clusters = []
    for cluster_id in set(labels):
        cluster_points = coords[labels == cluster_id]
        center = cluster_points.mean(axis=0).tolist()
        clusters.append({
            "cluster_id": int(cluster_id),
            "center": center,
            "passengers": len(cluster_points)
        })
    return clusters

def cluster_passengers(passengers, eps_km=0.5, min_samples=2):
    if not passengers:
        return {"cluster_summaries": []}
    coords = np.array([[p["latitude"], p["longitude"]] for p in passengers])
    eps_rad = eps_km / 6371.0088
    db = DBSCAN(eps=eps_rad, min_samples=min_samples, metric="haversine").fit(np.radians(coords))
    labels = db.labels_
    summaries = []
    for cluster_id in set(labels):
        if cluster_id == -1:
            continue
        cluster_points = coords[labels == cluster_id]
        center = cluster_points.mean(axis=0).tolist()
        summaries.append({
            "cluster_id": int(cluster_id),
            "latitude": center[0],
            "longitude": center[1],
            "passenger_count": len(cluster_points)
        })
    return {"cluster_summaries": summaries}

def cluster_requests(requests: list[dict]) -> list[dict]:
    if not requests:
        return []
    formatted_requests = []
    for i, r in enumerate(requests):
        formatted_requests.append({
            "passenger_id": r.get("passenger_id", f"p_{i}"),
            "latitude": r.get("lat", 0.0),
            "longitude": r.get("lon", 0.0)
        })
    result = cluster_passengers(
        passengers=formatted_requests, 
        eps_km=0.5, 
        min_samples=1 
    )
    formatted_clusters = []
    for summary in result.get("cluster_summaries", []):
        formatted_clusters.append({
            "cluster_id": summary["cluster_id"],
            "center": [summary["latitude"], summary["longitude"]],
            "passengers": summary["passenger_count"]
        })
    return formatted_clusters