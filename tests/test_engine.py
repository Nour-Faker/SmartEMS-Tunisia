import networkx as nx
import pytest

from dispatcher import dispatch_all
from router import calculate_route, crossroads_near_middle, edge_ahead, reroute


@pytest.fixture
def G():
    """1 -> 2 -> 4 est rapide, 1 -> 3 -> 4 est le détour."""
    g = nx.MultiDiGraph(crs="epsg:4326")
    for node, (lat, lon) in {1: (36.80, 10.10), 2: (36.81, 10.11),
                             3: (36.79, 10.11), 4: (36.80, 10.12)}.items():
        g.add_node(node, y=lat, x=lon)
    for u, v, t in [(1, 2, 60), (2, 4, 60), (1, 3, 120), (3, 4, 120)]:
        g.add_edge(u, v, travel_time=t)
        g.add_edge(v, u, travel_time=t)
    return g


START, PATIENT = (36.80, 10.10), (36.80, 10.12)


def test_reroute_takes_the_detour_when_road_ahead_is_blocked(G):
    route = calculate_route(G, *START, *PATIENT)["route"]
    assert route == [1, 2, 4]
    blocked = edge_ahead(G, route, *START)
    assert blocked == (1, 2)
    assert reroute(G, *START, *PATIENT, [blocked])["route"] == [1, 3, 4]


def test_reroute_returns_none_when_everything_is_blocked(G):
    assert reroute(G, *START, *PATIENT, [(1, 2), (1, 3)]) is None


def test_reroute_blocks_parallel_lanes_and_keeps_graph_intact(G):
    G.add_edge(1, 2, travel_time=50)
    before = G.number_of_edges()
    assert reroute(G, *START, *PATIENT, [(1, 2)])["route"] == [1, 3, 4]
    assert G.number_of_edges() == before


def test_travel_time_uses_fastest_parallel_edge(G):
    G.add_edge(1, 2, travel_time=10)
    assert calculate_route(G, *START, *PATIENT)["travel_time_seconds"] == 70


def test_edge_ahead_is_none_at_destination(G):
    assert edge_ahead(G, [1, 2, 4], *PATIENT) is None


def test_simulated_position_is_where_a_detour_exists(G):
    # Au milieu (noeud 2) la seule issue est le noeud 4 ; le carrefour est le noeud 1
    assert crossroads_near_middle(G, [1, 2, 4]) == 1


def test_most_urgent_patient_gets_the_last_ambulance(G):
    ambulances = [{"id": "A", "lat": START[0], "lon": START[1], "status": "available"}]
    alerts = [{"id": name, "triage_score": score,
               "patient_lat": PATIENT[0], "patient_lon": PATIENT[1]}
              for name, score in [("respiratory", 4), ("cardiac", 5)]]
    results = [(a["id"], d["action"]) for a, d in dispatch_all(G, ambulances, alerts)]
    assert results == [("cardiac", "dispatch"), ("respiratory", "no_ambulance_available")]
