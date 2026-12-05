import numpy as np
from sklearn.cluster import DBSCAN

# 1. WE RENAME YOUR FUNCTION SO IT DOESN'T CLASH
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


# 2. DIVYA'S ACTUAL ML FUNCTION (From PR #5)
def cluster_passengers(passengers, eps_km=0.5, min_samples=2):
    if not passengers:
        return {"passenger_clusters": [], "cluster_summaries": [], "noise_passenger_ids": []}
    
    # Extract coordinates
    coords = np.array([[p["latitude"], p["longitude"]] for p in passengers])
    
    # Note: eps is in radians for haversine, so we convert km to radians
    # (6371.0088 is Earth radius in km)
    eps_rad = eps_km / 6371.0088
    
    # Run DBSCAN with haversine metric
    db = DBSCAN(eps=eps_rad, min_samples=min_samples, metric="haversine").fit(np.radians(coords))
    labels = db.labels_
    
    clusters = []
    summaries = []
    noise_ids = []
    
    for cluster_id in set(labels):
        if cluster_id == -1:
            # Noise points (isolated passengers)
            for i in np.where(labels == -1)[0]:
                noise_ids.append(passengers[i]["passenger_id"])
            continue
            
        cluster_points = coords[labels == cluster_id]
        center = cluster_points.mean(axis=0).tolist()
        
        summaries.append({
            "cluster_id": int(cluster_id),
            "latitude": center[0],
            "longitude": center[1],
            "passenger_count": len(cluster_points)
        })
        
    return {
        "cluster_summaries": summaries,
        "noise_passenger_ids": noise_ids
    }


# 3. THE ADAPTER (Bridges your main.py to Divya's code)
def cluster_requests(requests: list[dict]) -> list[dict]:
    """
    Translates between your mock data format ('lat'/'lon') 
    and Divya's ML format ('latitude'/'longitude').
    """
    if not requests:
        return []

    # Translate to Divya's format
    formatted_requests = []
    for i, r in enumerate(requests):
        formatted_requests.append({
            "passenger_id": r.get("passenger_id", f"p_{i}"),
            "latitude": r.get("lat", 0.0),
            "longitude": r.get("lon", 0.0)
        })
    
    # Run Divya's code
    # (We use min_samples=1 so passengers aren't thrown into the "noise" bucket and lost)
    result = cluster_passengers(
        passengers=formatted_requests, 
        eps_km=0.5, 
        min_samples=1 
    )
    
    # Translate back to what main.py expects
    formatted_clusters = []
    for summary in result.get("cluster_summaries", []):
        formatted_clusters.append({
            "cluster_id": summary["cluster_id"],
            "center": [summary["latitude"], summary["longitude"]],
            "passengers": summary["passenger_count"]
        })
        
    return formatted_clusters