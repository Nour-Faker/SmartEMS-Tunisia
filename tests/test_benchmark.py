import random

import numpy as np
import pytest

import benchmark
from map_loader import load_tunis_map
from router import calculate_route


class FakeTimes:
    """2 ambulances, 1 hôpital par spécialité ; trafic sans effet"""
    def __init__(self, to_patient):
        labels = [level["label"] for level in benchmark.LEVELS.values()]
        n = len(to_patient[0])
        self.to_patient = {k: np.array(to_patient, float) for k in labels}
        self.to_hospital = {k: np.full((len(benchmark.HOSPITALS), n), 5.0) for k in labels}
        self.to_base = {k: np.full((len(benchmark.HOSPITALS), len(to_patient)), 5.0) for k in labels}


def call(minute, score):
    return {"minute": minute, "score": score, "type": "stroke" if score == 5 else "respiratory"}


def test_simple_uses_distance_and_smartems_uses_travel_time():
    times, distance = FakeTimes([[20], [8]]), np.array([[1.0], [2.0]])
    assert benchmark.simulate([call(0, 5)], 0, 2, "simple", times, distance) == [20]
    assert benchmark.simulate([call(0, 5)], 0, 2, "trajet", times, distance) == [8]


def test_waiting_critical_patient_goes_first_only_with_smartems():
    # Une ambulance, occupée 10 + 15 + 5 + 20 + 5 = 55 min par mission
    calls = [call(0, 4), call(1, 4), call(2, 5)]
    times, distance = FakeTimes([[10, 10, 10]]), np.ones((1, 3))
    assert benchmark.simulate(calls, 0, 1, "trajet", times, distance) == [10, 64, 118]
    assert benchmark.simulate(calls, 0, 1, "smartems", times, distance) == [10, 119, 63]


def test_matrix_times_match_the_router_used_by_the_app():
    G = load_tunis_map()
    calls = benchmark.generate_day(random.Random(1))[:3]
    times = benchmark.TravelTimes(G, benchmark.STATIONS, calls, benchmark.HOSPITALS)
    for hour in (2, 8):
        label = benchmark.traffic_level(hour)["label"]
        for i, c in enumerate(calls):
            for b, base in enumerate(benchmark.STATIONS):
                expected = calculate_route(G, base["lat"], base["lon"], c["lat"], c["lon"], hour=hour)
                assert times.to_patient[label][b, i] == pytest.approx(expected["travel_time_seconds"] / 60)
            hospital = benchmark.HOSPITALS[2]
            expected = calculate_route(G, c["lat"], c["lon"], hospital["lat"], hospital["lon"], hour=hour)
            assert times.to_hospital[label][2, i] == pytest.approx(expected["travel_time_seconds"] / 60)
