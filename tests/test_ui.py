"""Parcours complets des pages Streamlit avec la vraie carte de Tunis."""
import pytest
import streamlit as st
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


@pytest.mark.parametrize("amb, code", [("AMB-01", "1111"), ("AMB-02", "2222"), ("AMB-03", "3333")])
def test_driver_is_rerouted_after_obstacle(amb, code):
    at = open_page("driver.py")
    at.selectbox[0].set_value(amb)
    at.text_input[0].set_value(code)
    click(at, "Se connecter")
    click(at, "Calculer")
    original = at.session_state.driver_route["route"]
    click(at, "Signaler")
    assert at.session_state.rerouted
    assert not at.session_state.fallback_used
    blocked = set(at.session_state.blocked_edges_log)
    assert blocked & set(zip(original, original[1:]))
    new = at.session_state.driver_route["route"]
    assert not blocked & set(zip(new, new[1:]))
