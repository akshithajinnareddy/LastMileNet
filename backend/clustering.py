import numpy as np
from sklearn.cluster import DBSCAN

def cluster_requests(requests: list[dict]) -> list[dict]:
    if not requests:
        return []

    # Extract lat/lon into a NumPy array
    coords = np.array([[r["lat"], r["lon"]] for r in requests])
    
    # DBSCAN: eps is the max distance between two points to be considered a cluster.
    # 0.005 is roughly 500 meters. min_samples=1 means a single passenger can be a cluster.
    db = DBSCAN(eps=0.005, min_samples=1).fit(coords)
    labels = db.labels_

    clusters = []
    # Group points by their cluster label
    for cluster_id in set(labels):
        # Get all points in this cluster
        cluster_points = coords[labels == cluster_id]
        
        # Calculate the center (average lat/lon) of the cluster
        center = cluster_points.mean(axis=0).tolist()
        
        clusters.append({
            "cluster_id": int(cluster_id),
            "center": center,
            "passengers": len(cluster_points) # Number of people in this group
        })
        
    return clusters