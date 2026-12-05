import numpy as np
from sklearn.cluster import DBSCAN

def cluster_requests(requests: list[dict]) -> list[dict]:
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