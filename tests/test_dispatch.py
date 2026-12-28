"""
Cas résolus à la main. Chaque tableau donne les minutes de trajet :
une ligne par ambulance, une colonne par urgence. None = aucune route.
"""
import pytest
from pydantic import ValidationError

from smartems.dispatch import DispatchPolicy, GreedyPolicy
from smartems.domain import Ambulance, Emergency


def patient(id, level=5, waited=0):
    return Emergency(id=id, emergency_type="stroke", triage_score=level, waiting_minutes=waited,
                     patient_lat=36.8, patient_lon=10.2)


def solve(policy, emergencies, table, busy=()):
    """Retourne {urgence: (ambulance, minutes)} dans l'ordre des décisions"""
    ambulances = [
        Ambulance(id=name, lat=36.8, lon=10.2, status="en_route" if name in busy else "available")
        for name in table
    ]
    columns = {e.id: i for i, e in enumerate(emergencies)}
    decisions = policy.assign(emergencies, ambulances, lambda a, e: table[a.id][columns[e.id]])
    return {d.emergency_id: (d.ambulance_id, d.eta_minutes) for d in decisions}


def test_fastest_ambulance_is_sent():
    assert solve(GreedyPolicy(), [patient(1)], {"A": [9], "B": [4], "C": [7]}) == {1: ("B", 4)}


def test_busy_ambulance_is_ignored_even_if_closer():
    assert solve(GreedyPolicy(), [patient(1)], {"A": [2], "B": [6]}, busy=["A"]) == {1: ("B", 6)}


def test_most_urgent_patient_chooses_first():
    # A est la plus rapide pour les deux : le niveau 5, arrivé après, la prend
    result = solve(GreedyPolicy(), [patient(1, level=4), patient(2, level=5)], {"A": [3, 5], "B": [8, 9]})
    assert list(result.items()) == [(2, ("A", 5)), (1, ("B", 8))]


def test_same_level_serves_the_longest_wait_first():
    assert solve(GreedyPolicy(), [patient(1, waited=2), patient(2, waited=10)], {"A": [1, 6]}) == {2: ("A", 6)}


def test_perfect_ties_keep_the_given_order():
    assert solve(GreedyPolicy(), [patient(1), patient(2)], {"A": [5, 5], "B": [5, 5]}) == {1: ("A", 5), 2: ("B", 5)}


@pytest.mark.parametrize(("waited", "served"), [(29.9, 2), (30, 1)])
def test_waiting_limit_raises_a_patient_to_the_highest_level(waited, served):
    emergencies = [patient(1, level=4, waited=waited), patient(2, level=5)]
    assert list(solve(GreedyPolicy(max_wait_minutes=30), emergencies, {"A": [5, 5]})) == [served]


def test_without_limit_urgency_always_wins():
    emergencies = [patient(1, level=4, waited=500), patient(2, level=5)]
    assert list(solve(GreedyPolicy(max_wait_minutes=None), emergencies, {"A": [5, 5]})) == [2]


def test_limit_of_zero_is_first_come_first_served():
    # Tout le monde passe au niveau maximal : seule l'attente compte
    emergencies = [patient(1, level=5, waited=1), patient(2, level=4, waited=6)]
    assert list(solve(GreedyPolicy(max_wait_minutes=0), emergencies, {"A": [5, 5]})) == [2]


def test_another_cost_changes_the_choice_but_not_the_announced_time():
    distance = {"A": 1, "B": 2}  # A est plus près à vol d'oiseau, B arrive plus vite
    policy = GreedyPolicy(cost=lambda a, e: distance[a.id])
    assert solve(policy, [patient(1)], {"A": [20], "B": [8]}) == {1: ("A", 20)}


def test_unreachable_patient_does_not_use_an_ambulance():
    assert solve(GreedyPolicy(), [patient(1), patient(2, level=4)], {"A": [None, 7]}) == {2: ("A", 7)}


def test_ambulance_without_a_route_is_skipped():
    assert solve(GreedyPolicy(), [patient(1)], {"A": [None], "B": [12]}) == {1: ("B", 12)}


@pytest.mark.parametrize(("emergencies", "table"), [([], {"A": []}), ([patient(1)], {})])
def test_nothing_to_assign(emergencies, table):
    assert solve(GreedyPolicy(), emergencies, table) == {}


def test_greedy_is_not_optimal():
    """
    Le patient 1 prend A (4), il reste B au patient 2 (10) : total 14 minutes.
    L'autre choix, B pour 1 (5) et A pour 2 (3), ne coûterait que 8 minutes.
    """
    result = solve(GreedyPolicy(), [patient(1), patient(2)], {"A": [4, 3], "B": [5, 10]})
    assert result == {1: ("A", 4), 2: ("B", 10)}


def test_emergency_must_be_registered_before_dispatch():
    with pytest.raises(ValidationError, match="emergency_id"):
        solve(GreedyPolicy(), [patient(None)], {"A": [5]})


def test_a_policy_must_define_assign():
    class Incomplete(DispatchPolicy):
        pass

    with pytest.raises(TypeError, match="assign"):
        Incomplete()
