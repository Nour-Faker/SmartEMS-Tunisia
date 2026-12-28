"""Parcours complets des pages Streamlit avec la vraie carte de Tunis."""
from itertools import pairwise

import pytest
import streamlit as st
from conftest import ROOT
from streamlit.testing.v1 import AppTest

import store


def open_page(name):
    at = AppTest.from_file(str(ROOT / name), default_timeout=60).run()
    assert not at.exception
    return at


def click(at, label):
    next(b for b in at.button if label in b.label).click().run()
    assert not at.exception


@pytest.mark.parametrize("button, title", [
    ("Accéder au Dashboard", "Dispatcher"),
    ("Accéder à l'interface", "Chauffeur"),
])
def test_home_buttons_open_their_page(monkeypatch, button, title):
    # AppTest n'affiche pas la page cible de st.navigation : on vérifie
    # la cible, et le vrai switch_page doit l'accepter sans exception.
    targets = []
    real_switch = st.switch_page

    def spy(page):
        targets.append(page.title)
        real_switch(page)

    monkeypatch.setattr(st, "switch_page", spy)
    at = open_page("home.py")
    click(at, button)
    assert targets == [title]


def test_new_alert_clears_previous_route():
    at = open_page("dashboard.py")
    at.sidebar.selectbox[0].set_value("cardiac_arrest")
    click(at, "Lancer")
    assert at.session_state.route_coords
    at.sidebar.selectbox[0].set_value("general")
    click(at, "Lancer")
    assert at.session_state.route_coords is None


def test_multiple_simulation_lists_most_urgent_first():
    at = open_page("dashboard.py")
    click(at, "Simuler plusieurs")
    scores = [r["score"] for r in at.session_state.multiple_results]
    assert len(scores) == 3
    assert scores == sorted(scores, reverse=True)


CODES = {"AMB-01": "1111", "AMB-02": "2222", "AMB-03": "3333"}
ALERT = {"emergency_type": "stroke", "triage_score": 5, "patient_lat": 36.835, "patient_lon": 10.19}


def login(amb):
    at = open_page("driver.py")
    at.selectbox[0].set_value(amb)
    at.text_input[0].set_value(CODES[amb])
    click(at, "Se connecter")
    return at


def test_driver_receives_and_completes_dispatched_mission():
    driver = login("AMB-02")
    assert "en attente" in driver.info[0].value

    dashboard = open_page("dashboard.py")
    click(dashboard, "Lancer")
    assert dashboard.session_state.decision["ambulance_id"] == "AMB-02"

    driver.run()
    assert not driver.exception
    assert driver.metric[0].value == "cardiac_arrest"
    assert driver.session_state.driver_route["route"]

    # Reconnexion à chaque étape : la mission doit survivre à un rechargement
    # (et AppTest garde des widgets disparus après st.rerun)
    for button in ["sur place", "Patient à bord", "Arrivé à l'hôpital", "terminée"]:
        click(login("AMB-02"), button)
    idle = login("AMB-02")
    assert "en attente" in idle.info[0].value
    assert store.is_away(store.list_ambulances()[1])
    click(idle, "retour à la base")
    assert not store.is_away(store.list_ambulances()[1])
    dashboard.run()
    assert any("Aucune mission" in i.value for i in dashboard.info)


def test_waiting_patient_gets_the_ambulance_that_finishes_first():
    for amb in CODES:
        mission = store.create_mission(amb, ALERT, 1)
        if amb == "AMB-03":
            store.advance_mission(mission, "en_route")
            store.start_transport(mission, "La Rabta", 1)
            store.advance_mission(mission, "to_hospital")
    dashboard = open_page("dashboard.py")
    click(dashboard, "Lancer")
    assert any("liste d'attente" in w.value for w in dashboard.warning)
    assert any("Liste d'attente (1)" in s.value for s in dashboard.subheader)

    click(login("AMB-03"), "terminée")
    assert store.active_mission("AMB-03")["emergency_type"] == "cardiac_arrest"
    dashboard.run()
    assert not dashboard.exception
    assert any("AMB-03 envoyée" in s.value for s in dashboard.success)
    assert not any("Liste d'attente" in s.value for s in dashboard.subheader)

    click(dashboard, "Réinitialiser")
    assert store.active_missions() == []


@pytest.mark.parametrize("amb", CODES)
def test_driver_is_rerouted_after_obstacle(amb):
    mission = store.create_mission(amb, ALERT, 99)
    at = login(amb)
    original = at.session_state.driver_route["route"]
    click(at, "Signaler")
    assert at.session_state.rerouted
    assert store.active_mission(amb)["id"] == mission
    assert store.active_mission(amb)["eta_minutes"] < 99
    blocked = set(at.session_state.blocked_edges_log)
    assert blocked & set(pairwise(original))
    new = at.session_state.driver_route["route"]
    assert not blocked & set(pairwise(new))


def test_transport_goes_to_a_suitable_hospital_and_can_be_rerouted():
    mission = store.create_mission("AMB-01", ALERT, 5)
    store.advance_mission(mission, "en_route")
    click(login("AMB-01"), "Patient à bord")
    assert store.active_mission("AMB-01")["hospital"] == "Institut de Neurologie"
    at = login("AMB-01")
    assert at.session_state.driver_route["route"]
    click(at, "Signaler")
    assert at.session_state.rerouted
    assert store.active_mission("AMB-01")["hospital"] == "Institut de Neurologie"


def test_blocked_ambulance_with_patient_changes_hospital_not_ambulance(monkeypatch):
    import router
    mission = store.create_mission("AMB-01", ALERT, 5)
    store.advance_mission(mission, "en_route")
    store.start_transport(mission, "Mongi Slim", 9)
    at = login("AMB-01")
    monkeypatch.setattr(router, "reroute", lambda *a, **k: None)
    click(at, "Signaler")
    current = store.active_mission("AMB-01")
    assert current["id"] == mission
    assert current["hospital"] == "Institut de Neurologie"


def test_rush_hour_changes_eta_but_not_medical_score():
    results = {}
    for hour in (2, 8):
        at = open_page("dashboard.py")
        at.sidebar.selectbox[0].set_value("respiratory")
        at.sidebar.slider(key="hour").set_value(hour)
        click(at, "Lancer")
        results[hour] = (at.session_state.score, at.session_state.decision["eta_minutes"])
        assert store.active_missions()[0]["hour"] == hour
        store.reset()
    assert results[2][0] == results[8][0] == 4
    assert results[8][1] > results[2][1]


def test_alert_outside_the_map_is_refused():
    at = open_page("dashboard.py")
    at.sidebar.number_input[0].set_value(35.82)  # Sousse
    at.sidebar.number_input[1].set_value(10.63)
    click(at, "Lancer")
    assert any("hors de la zone" in e.value for e in at.error)
    assert store.active_missions() == []


def test_map_covers_every_zone_and_hospital():
    from emergency_generator import TUNIS_ZONES
    from hospitals import HOSPITALS
    from map_loader import load_tunis_map
    from router import is_covered
    G = load_tunis_map()
    for place in TUNIS_ZONES + HOSPITALS:
        assert is_covered(G, place["lat"], place["lon"], max_meters=500), place["name"]


def test_trapped_driver_transfers_mission_to_free_ambulance(monkeypatch):
    import router
    mission = store.create_mission("AMB-01", ALERT, 5)
    store.create_mission("AMB-02", ALERT, 5)  # occupée : doit être ignorée
    at = login("AMB-01")
    monkeypatch.setattr(router, "reroute", lambda *a, **k: None)
    click(at, "Signaler")
    assert store.active_mission("AMB-01") is None
    assert store.active_mission("AMB-03")["id"] == mission
    assert any("AMB-03" in e.value for e in at.error)
