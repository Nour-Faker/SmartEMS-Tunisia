import random

import numpy as np
import pytest

import benchmark
import dispatcher
from map_loader import load_tunis_map
from router import calculate_route


class FakeTimes:
    """Temps donnés depuis les bases ; 4 min depuis un hôpital ; trafic sans effet"""
    def __init__(self, from_bases):
        labels = [level["label"] for level in benchmark.TRAFFIC_LEVELS.values()]
        shape = (len(benchmark.HOSPITALS), len(from_bases[0]))
        self.to_patient = {k: np.vstack([from_bases, np.full(shape, 4.0)]) for k in labels}
        self.to_hospital = {k: np.full(shape, 5.0) for k in labels}
        self.to_base = {k: np.full((shape[0], len(from_bases)), 5.0) for k in labels}


def call(minute, score):
    return {"minute": minute, "score": score, "type": "stroke" if score == 5 else "respiratory",
            "lat": 36.8, "lon": 10.2}


def simulate(calls, fleet, method, from_bases, distances):
    straight_line = np.vstack([distances, np.ones((len(benchmark.HOSPITALS), len(calls)))])
    return benchmark.simulate(calls, 0, fleet, method, FakeTimes(from_bases), straight_line)


def test_simple_uses_distance_and_smartems_uses_travel_time():
    args = [[20.0], [8.0]], [[1.0], [2.0]]
    assert simulate([call(0, 5)], 2, "simple", *args) == [20]
    assert simulate([call(0, 5)], 2, "trajet", *args) == [8]


def order(calls, method):
    # Une ambulance : occupée 10 + 15 + 5 + 20 = 50 min, puis 4 min de trajet depuis l'hôpital
    n = len(calls)
    return simulate(calls, 1, method, [[10.0] * n], [[1.0] * n])


def test_critical_patient_goes_first_unless_the_other_waited_too_long():
    recent = [call(0, 4), call(40, 4), call(41, 5)]
    assert order(recent, "trajet") == [10, 14, 57]
    assert order(recent, "strict") == order(recent, "smartems") == [10, 58, 13]
    # Le patient de niveau 4 attend depuis 49 min quand l'ambulance se libère
    long_wait = [call(0, 4), call(1, 4), call(41, 5)]
    assert order(long_wait, "strict") == [10, 97, 13]
    assert order(long_wait, "smartems") == [10, 53, 57]


def test_simulation_follows_the_policy_of_the_app(monkeypatch):
    calls = [call(0, 4), call(1, 4), call(41, 5)]
    monkeypatch.setattr(dispatcher.POLICY, "max_wait_minutes", None)
    assert order(calls, "smartems") == order(calls, "strict")


def test_idle_ambulance_leaves_from_the_hospital_then_from_its_base():
    # Libre à 50 min à l'hôpital, de retour à la base à 55 min
    assert order([call(0, 5), call(52, 5)], "smartems") == [10, 4]
    assert order([call(0, 5), call(56, 5)], "smartems") == [10, 10]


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
            expected = calculate_route(G, hospital["lat"], hospital["lon"], c["lat"], c["lon"], hour=hour)
            row = len(benchmark.STATIONS) + 2
            assert times.to_patient[label][row, i] == pytest.approx(expected["travel_time_seconds"] / 60)
            expected = calculate_route(G, c["lat"], c["lon"], hospital["lat"], hospital["lon"], hour=hour)
            assert times.to_hospital[label][2, i] == pytest.approx(expected["travel_time_seconds"] / 60)
