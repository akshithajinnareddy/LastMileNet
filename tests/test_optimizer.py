import pytest

from backend.mock_data import DEMO_DEPOT, generate_metro_burst, generate_passengers
from backend.optimizer import Passenger, allocate_shuttle, haversine_km, nearest_neighbour_route
from backend.simulation import SimulationConfig, simulate


def test_metro_burst_changes_arrivals_but_keeps_the_same_riders_and_destinations():
    baseline = generate_passengers()
    burst = generate_metro_burst()

    assert burst == generate_metro_burst()
    assert [(p.id, p.coordinates, p.cluster_id) for p in burst] == [
        (p.id, p.coordinates, p.cluster_id) for p in baseline
    ]
    assert sum(15 <= p.arrival_time < 20 for p in burst) == 48
    assert all(0 <= p.arrival_time < 50 for p in burst)


def rider(id, arrival=0, cluster=0, longitude=0):
    return Passenger(id, 0, longitude, cluster, arrival)


def test_greedy_allocation_prioritizes_oldest_cluster_and_fills_spare_seats():
    waiting = [rider(1), rider(2, 1, cluster=1), rider(3, 2)]

    assert allocate_shuttle(waiting, 2) == (waiting[0], waiting[2])
    assert allocate_shuttle(waiting, 3) == (waiting[0], waiting[2], waiting[1])
    assert allocate_shuttle([], 2) == ()


def test_haversine_and_nearest_neighbour_round_trip():
    depot, near, far = (0, 0), (0, 1), (0, 3)

    assert haversine_km(depot, near) == pytest.approx(111.195, abs=0.001)
    assert haversine_km(depot, depot) == 0
    route = nearest_neighbour_route(depot, [far, near, near, depot])
    assert route.coordinates == (depot, near, far, depot)
    assert route.distance_km == pytest.approx(6 * haversine_km(depot, near))


def test_fixed_dispatch_skips_busy_slots_and_reuses_shuttle():
    config = SimulationConfig(
        depot=(0, 0), duration_minutes=12, fleet_size=1, vehicle_capacity=1,
        fixed_interval_minutes=3, turnaround_minutes=4,
    )
    result = simulate([rider(1), rider(2, 1), rider(3, 7), rider(4, 12)], config, "fixed")

    assert [trip.departure_time for trip in result.trips] == [0, 6, 12]
    assert {trip.vehicle_id for trip in result.trips} == {"shuttle-1"}
    assert result.unserved_passengers == (rider(4, 12),)
    assert result.metrics.total_demand == 4
    assert result.metrics.average_wait_minutes == pytest.approx(10 / 3)


def test_dynamic_dispatch_leaves_when_full_or_oldest_reaches_wait_threshold():
    config = SimulationConfig(depot=(0, 0), fleet_size=2, vehicle_capacity=2, max_wait_minutes=5)
    result = simulate([rider(3, 3, cluster=-1), rider(1), rider(2, 2)], config, "dynamic")

    assert [trip.departure_time for trip in result.trips] == [2, 8]
    assert [tuple(p.id for p in trip.passengers) for trip in result.trips] == [(1, 2), (3,)]
    assert result.metrics.average_wait_minutes == pytest.approx(7 / 3)
    assert result.metrics.max_wait_minutes == 5
    assert result.metrics.occupancy == 0.75
    assert result.metrics.passengers_unserved == 0


def test_dynamic_dispatch_handles_wait_deadline_while_the_fleet_is_busy():
    config = SimulationConfig(depot=(0, 0), fleet_size=1, vehicle_capacity=2, max_wait_minutes=1)
    result = simulate([rider(1, longitude=0.01), rider(2), rider(3, 1)], config, "dynamic")

    first, second = result.trips
    assert first.departure_time == 0
    assert second.departure_time == first.available_again_at
    assert result.metrics.total_distance_km == pytest.approx(first.route.distance_km)


@pytest.mark.parametrize("policy", ["fixed", "dynamic"])
def test_empty_demand_and_unavailable_fleet(policy):
    empty = simulate([], SimulationConfig(depot=(0, 0)), policy)
    assert empty.trips == empty.unserved_passengers == ()
    assert empty.metrics.total_demand == empty.metrics.occupancy == 0

    no_fleet = simulate([rider(1), rider(2, 61)], SimulationConfig(depot=(0, 0), fleet_size=0), policy)
    assert no_fleet.trips == ()
    assert no_fleet.unserved_passengers == (rider(1),)
    assert no_fleet.metrics.passengers_served == 0
    assert no_fleet.metrics.total_demand == no_fleet.metrics.passengers_unserved == 1


@pytest.mark.parametrize("policy", ["fixed", "dynamic"])
def test_seeded_simulation_accounts_for_every_rider_once_without_exceeding_capacity(policy):
    passengers = generate_passengers()
    assert passengers == generate_passengers()
    result = simulate(passengers, SimulationConfig(depot=DEMO_DEPOT), policy)
    boarded = [p for trip in result.trips for p in trip.passengers]

    assert len(passengers) == 60
    assert sorted(p.id for p in [*boarded, *result.unserved_passengers]) == list(range(1, 61))
    assert all(0 < len(trip.passengers) <= trip.capacity for trip in result.trips)
    assert all(p.arrival_time <= trip.departure_time for trip in result.trips for p in trip.passengers)
    assert result.metrics.passengers_served == len(boarded)


def test_duplicate_ids_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        simulate([rider(1), rider(1, 1)], SimulationConfig(depot=DEMO_DEPOT), "dynamic")
