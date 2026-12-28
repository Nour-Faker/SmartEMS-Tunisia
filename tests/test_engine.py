import sqlite3

import networkx as nx
import pytest
from pydantic import ValidationError

import hospitals
import main
import store
from dispatcher import assign_waiting, dispatch_missions
from router import calculate_route, crossroads_near_middle, distance_km, edge_ahead, reroute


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


def test_distance_accounts_for_latitude():
    # AMB-02 -> La Marsa : 12,7 km à vol d'oiseau
    assert distance_km(36.85, 10.19, 36.8878, 10.3247) == pytest.approx(12.7, abs=0.1)


def test_simulated_position_is_where_a_detour_exists(G):
    # Au milieu (noeud 2) la seule issue est le noeud 4 ; le carrefour est le noeud 1
    assert crossroads_near_middle(G, [1, 2, 4]) == 1


def alert(name="cardiac_arrest", score=5):
    return {"emergency_type": name, "triage_score": score,
            "patient_lat": PATIENT[0], "patient_lon": PATIENT[1]}


def test_most_urgent_patient_gets_the_last_ambulance(G):
    store.create_mission("AMB-02", alert(), 1)
    store.create_mission("AMB-03", alert(), 1)
    results = dispatch_missions(G, [alert("respiratory", 4), alert("cardiac_arrest", 5)])
    assert [(a["emergency_type"], d["action"]) for a, d in results] == [
        ("cardiac_arrest", "dispatch"), ("respiratory", "waiting")]
    assert store.active_mission("AMB-01")["emergency_type"] == "cardiac_arrest"


def test_low_priority_alert_creates_no_mission(G):
    dispatch_missions(G, [alert("fall", 2)])
    assert store.active_missions() == []


@pytest.mark.parametrize("error", [{"patient_lat": 500}, {"triage_score": 9}, {"emergency_type": "strok"}])
def test_invalid_alert_is_refused_before_anything_is_saved(G, error):
    with pytest.raises(ValidationError):
        dispatch_missions(G, [alert(), {**alert(), **error}])
    assert store.active_missions() == store.waiting_missions() == []


def test_command_line_alert_sends_an_ambulance(G, monkeypatch):
    monkeypatch.setattr(main, "load_tunis_map", lambda: G)
    monkeypatch.setattr(main, "ambulances", [dict(a) for a in main.ambulances])
    sent = [main.handle_alert("stroke", *PATIENT) for _ in range(4)]
    assert len({d.get("ambulance_id") for d in sent[:3]}) == 3
    assert [d["action"] for d in sent] == ["dispatch"] * 3 + ["no_ambulance_available"]


def test_ambulance_cannot_have_two_active_missions():
    assert store.create_mission("AMB-01", alert(), 1)
    assert store.create_mission("AMB-01", alert(), 1) is None


def test_dispatch_retries_when_ambulance_is_taken_meanwhile(G, monkeypatch):
    real_assign, calls = store.assign_mission, []

    def raced(mission_id, ambulance_id, eta):
        if not calls:
            store.create_mission(ambulance_id, alert(), eta)  # un autre dispatcher passe avant
        calls.append(ambulance_id)
        return real_assign(mission_id, ambulance_id, eta)

    monkeypatch.setattr(store, "assign_mission", raced)
    [(_, decision)] = dispatch_missions(G, [alert()])
    assert decision["action"] == "dispatch"
    assert len(set(calls)) == 2


def finish(ambulance_id):
    mission = store.active_mission(ambulance_id)["id"]
    store.advance_mission(mission, "en_route")
    store.start_transport(mission, "La Rabta", 1)
    store.advance_mission(mission, "to_hospital")
    assert store.advance_mission(mission, "at_hospital")


def test_free_ambulance_goes_to_the_most_urgent_then_oldest_waiting_patient(G):
    for station in store.STATIONS:
        store.create_mission(station["id"], alert(), 1)
    for name, score in [("respiratory", 4), ("stroke", 5), ("cardiac_arrest", 5)]:
        [(_, decision)] = dispatch_missions(G, [alert(name, score)])
        assert decision["action"] == "waiting"
    served = []
    for _ in range(3):
        finish("AMB-01")
        assign_waiting(G)
        served.append(store.active_mission("AMB-01")["emergency_type"])
    assert served == ["stroke", "cardiac_arrest", "respiratory"]
    assert store.waiting_missions() == []


def test_new_alert_does_not_overtake_a_more_urgent_waiting_patient(G):
    for station in store.STATIONS:
        store.create_mission(station["id"], alert(), 1)
    dispatch_missions(G, [alert("stroke", 5)])
    finish("AMB-02")  # libre, mais la liste n'a pas encore été relue
    [(_, decision)] = dispatch_missions(G, [alert("respiratory", 4)])
    assert decision["action"] == "waiting"
    assert store.active_mission("AMB-02")["emergency_type"] == "stroke"


def test_waiting_patient_is_assigned_only_once():
    mission = store.create_mission(None, alert(), None)
    assert store.assign_mission(mission, "AMB-01", 3)
    assert not store.assign_mission(mission, "AMB-02", 3)


def test_mission_lifecycle_frees_the_ambulance():
    mission = store.create_mission("AMB-01", alert(), 1)
    for step in ["en_route", "on_scene", "to_hospital", "at_hospital"]:
        assert store.list_ambulances()[0]["status"] == step
        for expected in (True, False):  # le double clic est ignoré
            if step == "on_scene":
                assert store.start_transport(mission, "La Rabta", 7) is expected
            else:
                assert store.advance_mission(mission, step) is expected
    assert store.list_ambulances()[0]["status"] == "available"


def test_mission_is_not_transferred_to_a_busy_ambulance():
    mission = store.create_mission("AMB-01", alert(), 1)
    store.create_mission("AMB-02", alert(), 1)
    stuck = (36.81, 10.17)
    assert not store.reassign_mission(mission, "AMB-01", stuck, "AMB-02", 1)
    assert store.reassign_mission(mission, "AMB-01", stuck, "AMB-03", 1)
    freed = store.list_ambulances()[0]
    assert (freed["status"], freed["lat"], freed["lon"]) == ("available", *stuck)


def position(index=0):
    ambulance = store.list_ambulances()[index]
    return ambulance["lat"], ambulance["lon"]


def test_ambulance_position_follows_the_mission_until_reset():
    base = (store.STATIONS[0]["lat"], store.STATIONS[0]["lon"])
    a = alert()
    mission = store.create_mission("AMB-01", a, 1)
    assert position() == base
    store.advance_mission(mission, "en_route")
    assert position() == (a["patient_lat"], a["patient_lon"])
    store.start_transport(mission, "Mongi Slim", 1)
    store.advance_mission(mission, "to_hospital")
    store.advance_mission(mission, "at_hospital")
    hospital = hospitals.get_hospital("Mongi Slim")
    assert position() == (hospital["lat"], hospital["lon"])
    store.reset()
    assert position() == base


def test_next_dispatch_starts_from_the_hospital(G):
    for ambulance, place in [("AMB-01", (36.80, 10.10)), ("AMB-02", (36.80, 10.10)),
                             ("AMB-03", (36.80, 10.12))]:
        with store._connect() as conn:
            store._set_position(conn, ambulance, *place)
    [(_, decision)] = dispatch_missions(G, [{**alert(), "patient_lat": 36.80, "patient_lon": 10.12}])
    assert (decision["ambulance_id"], decision["eta_minutes"]) == ("AMB-03", 0)


def test_return_to_base_is_ignored_during_a_mission():
    mission = store.create_mission("AMB-01", alert(), 1)
    store.advance_mission(mission, "en_route")
    store.return_to_base("AMB-01")
    assert store.is_away(store.list_ambulances()[0])


def wait_since(mission, minutes):
    with store._connect() as conn:
        conn.execute("UPDATE missions SET created_at = datetime('now', ?) WHERE id = ?",
                     (f"-{minutes} minutes", mission))


def test_patient_waiting_too_long_is_no_longer_overtaken():
    level4 = store.create_mission(None, alert("respiratory", 4), None)
    level5 = store.create_mission(None, alert("stroke", 5), None)
    wait_since(level4, store.MAX_WAIT_MINUTES - 1)
    assert [m["id"] for m in store.waiting_missions()] == [level5, level4]
    wait_since(level4, store.MAX_WAIT_MINUTES + 1)
    assert [m["id"] for m in store.waiting_missions()] == [level4, level5]
    assert store.waiting_missions()[0]["triage_score"] == 4  # le score médical ne change pas


def test_patients_are_served_in_the_displayed_order(G):
    for ambulance in ("AMB-01", "AMB-02", "AMB-03"):
        store.create_mission(ambulance, alert(), 1)
    limit = store.MAX_WAIT_MINUTES
    for score, waited in [(4, 5), (5, 1), (4, limit), (5, limit + 5), (4, limit - 1)]:
        wait_since(store.create_mission(None, alert("respiratory", score), None), waited)
    displayed, served = [m["id"] for m in store.waiting_missions()], []
    while store.waiting_missions():
        finish("AMB-01")
        assign_waiting(G)
        served.append(store.active_mission("AMB-01")["id"])
    assert served == displayed


def test_first_version_database_is_upgraded_without_losing_missions(tmp_path, monkeypatch):
    path = tmp_path / "v1.db"
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE missions (id INTEGER PRIMARY KEY AUTOINCREMENT, ambulance_id TEXT NOT NULL,
            emergency_type TEXT NOT NULL, triage_score INTEGER NOT NULL, patient_lat REAL NOT NULL,
            patient_lon REAL NOT NULL, eta_minutes REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'en_route'
            CHECK (status IN ('en_route', 'on_scene', 'at_hospital', 'completed')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE UNIQUE INDEX one_active_mission ON missions (ambulance_id) WHERE status != 'completed';
        INSERT INTO missions (ambulance_id, emergency_type, triage_score, patient_lat, patient_lon,
            eta_minutes, status) VALUES ('AMB-02', 'stroke', 5, 36.8, 10.1, 3, 'on_scene');
    """)
    conn.close()
    monkeypatch.setenv("SMARTEMS_DB", str(path))
    mission = store.active_mission("AMB-02")
    assert mission["emergency_type"] == "stroke"
    assert store.start_transport(mission["id"], "Institut de Neurologie", 4)
    assert store.create_mission("AMB-02", alert(), 1) is None


@pytest.fixture
def two_hospitals(monkeypatch):
    near = {"name": "proche", "lat": 36.81, "lon": 10.11, "treats": {"fall"}}
    far = {"name": "neuro", "lat": 36.80, "lon": 10.12, "treats": {"stroke", "fall"}}
    monkeypatch.setattr(hospitals, "HOSPITALS", [far, near])


def test_nearest_suitable_hospital_is_chosen(G, two_hospitals):
    assert hospitals.choose_hospital(G, *START, "fall")[0]["name"] == "proche"
    assert hospitals.choose_hospital(G, *START, "stroke")[0]["name"] == "neuro"


def test_unsuitable_hospital_is_better_than_none(G, two_hospitals):
    blocked = [(2, 4), (3, 4)]  # l'hôpital adapté est inaccessible
    assert hospitals.choose_hospital(G, *START, "stroke", blocked)[0]["name"] == "proche"


def test_rush_hour_lengthens_trip_and_avoids_main_roads(G):
    # Route rapide par un grand axe : 120 s fluide, 216 s en pointe.
    # Détour par de petites rues : 160 s fluide, 208 s en pointe.
    for u, v in [(1, 2), (2, 4)]:
        G[u][v][0]["major"] = True
    for u, v in [(1, 3), (3, 4)]:
        G[u][v][0]["travel_time"] = 80
    night = calculate_route(G, *START, *PATIENT, hour=2)
    rush = calculate_route(G, *START, *PATIENT, hour=8)
    assert (night["route"], night["travel_time_seconds"]) == ([1, 2, 4], 120)
    assert rush["route"] == [1, 3, 4]
    assert rush["travel_time_seconds"] == pytest.approx(208)


def test_dispatch_eta_and_mission_use_the_alert_hour(G):
    # Patient loin des bases, qui sont toutes proches du noeud 4
    far = {**alert(), "patient_lat": START[0], "patient_lon": START[1]}
    [(_, night)] = dispatch_missions(G, [{**far, "hour": 2}])
    assert store.active_missions()[0]["hour"] == 2
    store.reset()
    [(_, rush)] = dispatch_missions(G, [{**far, "hour": 8}])
    assert rush["eta_minutes"] > night["eta_minutes"]


def test_second_version_database_keeps_hospital(tmp_path, monkeypatch):
    path = tmp_path / "v2.db"
    conn = sqlite3.connect(path)
    conn.executescript(store.CREATE_MISSIONS.replace("hospital       TEXT,", "hospital TEXT")
                       .replace("hour           INTEGER", "") + ";" + store.CREATE_INDEX + ";"
                       + """INSERT INTO missions (ambulance_id, emergency_type, triage_score,
        patient_lat, patient_lon, eta_minutes, status, hospital)
        VALUES ('AMB-01', 'stroke', 5, 36.8, 10.1, 3, 'to_hospital', 'La Rabta');
        PRAGMA user_version = 2;""")
    conn.close()
    monkeypatch.setenv("SMARTEMS_DB", str(path))
    mission = store.active_mission("AMB-01")
    assert (mission["hospital"], mission["hour"]) == ("La Rabta", None)


def test_every_emergency_type_has_a_suitable_hospital():
    from triage_scorer import URGENCY_LEVELS
    for emergency in URGENCY_LEVELS:
        assert any(emergency in h["treats"] for h in hospitals.HOSPITALS), emergency
