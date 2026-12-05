import numpy as np
from sklearn.cluster import DBSCAN

# We are using your original working DBSCAN logic to guarantee the API works.
def cluster_requests(requests: list[dict]) -> list[dict]:
    if not requests:
        return []

    # Extract lat/lon into a NumPy array
    coords = np.array([[r["lat"], r["lon"]] for r in requests])
    
    # DBSCAN: eps is the max distance between two points (0.005 is roughly 500m)
    db = DBSCAN(eps=0.005, min_samples=1).fit(coords)
    labels = db.labels_

    clusters = []
    # Group points by their cluster label
    for cluster_id in set(labels):
        cluster_points = coords[labels == cluster_id]
        
        # Calculate the center (average lat/lon) of the cluster
        center = cluster_points.mean(axis=0).tolist()
        
        clusters.append({
            "cluster_id": int(cluster_id),
            "center": center,
            "passengers": len(cluster_points) # Number of people in this group
        })
        
    return clusters