"""Parcours complets des pages Streamlit avec la vraie carte de Tunis."""
import pytest
import streamlit as st
import store
from streamlit.testing.v1 import AppTest

from conftest import ROOT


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
    for button in ["sur place", "hôpital", "terminée"]:
        click(login("AMB-02"), button)
    assert "en attente" in login("AMB-02").info[0].value
    dashboard.run()
    assert any("Aucune mission" in i.value for i in dashboard.info)


def test_dashboard_reports_when_every_ambulance_is_busy():
    for amb in CODES:
        store.create_mission(amb, ALERT, 1)
    at = open_page("dashboard.py")
    click(at, "Lancer")
    assert any("Aucune ambulance" in e.value for e in at.error)
    click(at, "Réinitialiser")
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
    assert blocked & set(zip(original, original[1:]))
    new = at.session_state.driver_route["route"]
    assert not blocked & set(zip(new, new[1:]))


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
