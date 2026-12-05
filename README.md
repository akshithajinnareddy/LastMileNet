# LastMileNet

AI-assisted metro feeder and micro-shuttle planning for the Pattanagere-Kengeri corridor in Bengaluru.

This repository is a project scaffold, not a finished application. The API contract is in [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md).

## Project areas

- `frontend/`: React dashboard, maps, and charts. The UI team owns this folder and communicates with the backend through the documented API contract.
- `backend/`: FastAPI endpoints, request validation, and integration between prediction, clustering, optimization, and simulation.
- `backend/prediction.py` and `backend/clustering.py`: ML ownership. These modules are reserved for Random Forest demand prediction and DBSCAN demand clustering.
- `backend/optimizer.py` and `backend/simulation.py`: optimization ownership. These modules are reserved for shuttle allocation, routing, dispatch, and simulation orchestration, with a greedy fallback if OR-Tools is unavailable or unsuitable.
- `docs/`: shared API and team-facing documentation. Agree on contract changes before frontend and backend work proceeds independently.
- `data/synthetic/`: generated or synthetic development data only. Do not commit private or identifiable passenger data.
- `tests/`: API, ML, and optimization tests. Add focused tests as each module gains behavior.

Suggested ownership for four developers: frontend; API/contracts and integration; ML; optimization/simulation. Coordinate shared contract changes through review rather than editing another owner's implementation directly.

## Prerequisites

- Node.js and npm
- Python 3.10 or newer
- Git

## Install

From the repository root, create and activate a virtual environment, then install backend dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

In a second terminal, install frontend dependencies:

```bash
cd frontend
npm install
```

Dependencies are declared in the manifests; they are not installed as part of this scaffold.

## Run

Start the backend from the repository root with the virtual environment active:

```bash
python -m uvicorn backend.main:app --reload
```

The API health check is at `http://127.0.0.1:8000/health`, and interactive API docs are at `http://127.0.0.1:8000/docs`.

Start the frontend in the second terminal:

```bash
cd frontend
npm run dev
```

Vite prints the local frontend URL, typically `http://localhost:5173`.

## Test

With the backend virtual environment active, run from the repository root:

```bash
python -m pytest
```

ML tests are intentionally marked as pending until that module is implemented.

## Shuttle optimization demo

Generate the offline browser replay from the repository root, then open `demo/shuttle-dispatch.html`:

```bash
python -m backend.demo
```

Choose **Baseline** or **Metro arrival burst** and press **Play**. Both scenarios use the same 60 riders and destinations. In the burst preset, 48 riders arrive in minutes 15–19. The replay compares both policies on each passenger list and works offline after generation.

For the original baseline summary in the terminal:

```bash
python -m backend.mock_data
```

The demo runs both dispatch policies on the same 60 synthetic passengers. Fixed dispatch offers one departure per scheduled interval. Dynamic dispatch leaves when there are enough riders to fill a shuttle or the oldest rider reaches the configured wait threshold and a shuttle is available. Boarding starts with the oldest rider, then prioritizes their cluster and fills any remaining seats from the queue. Routes visit the nearest remaining destination using Haversine distance, then return to the depot.

For integration, create `Passenger` records from `id`, `latitude`, `longitude`, `cluster_id`, and `arrival_time` (minutes since the simulation started). Pass them to `simulate(passengers, config, policy)` in `backend.simulation` to get trips, ordered route coordinates, unserved passengers, and summary metrics. The simulation counts a passenger as served at departure and uses round-trip distances at a configurable constant speed to determine when each shuttle is available again. Occupancy is the fraction of dispatched seats filled. The shared FastAPI endpoint can call this function once its demand inputs are mapped to passenger records.
