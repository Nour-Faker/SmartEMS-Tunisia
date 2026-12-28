import math

import pytest
from pydantic import ValidationError

import store
from smartems.domain import Ambulance, AmbulanceStatus, Assignment, Emergency, EmergencyType
from triage_scorer import URGENCY_LEVELS

EMERGENCY = {"emergency_type": "stroke", "triage_score": 5, "patient_lat": 36.80, "patient_lon": 10.18}
AMBULANCE = {"id": "AMB-01", "lat": 36.81, "lon": 10.16, "status": "available"}
ASSIGNMENT = {"emergency_id": 1, "ambulance_id": "AMB-01", "eta_minutes": 4.5}


def rejected_field(model, data):
    """Champ refusé : vérifie que l'erreur vient bien de la valeur testée"""
    with pytest.raises(ValidationError) as error:
        model(**data)
    [detail] = error.value.errors()
    return detail["loc"][0]


def test_emergency_accepts_the_alerts_used_by_the_app():
    emergency = Emergency(**EMERGENCY, hour=8)
    assert emergency.emergency_type is EmergencyType.STROKE
    assert (emergency.triage_score, emergency.hour, emergency.id) == (5, 8, None)


@pytest.mark.parametrize("score", [1, 5])
def test_emergency_accepts_the_limits_of_the_triage_scale(score):
    assert Emergency(**EMERGENCY | {"triage_score": score}).triage_score == score


@pytest.mark.parametrize(("field", "value"), [
    ("triage_score", 0),
    ("triage_score", 6),
    ("triage_score", 4.5),
    ("triage_score", True),
    ("patient_lat", 500),
    ("patient_lat", -90.1),
    ("patient_lat", math.nan),
    ("patient_lon", 180.1),
    ("patient_lon", math.inf),
    ("waiting_minutes", -1),
    ("hour", -1),
    ("hour", 24),
    ("emergency_type", "strok"),
    ("houre", 8),
])
def test_emergency_rejects_invalid_data(field, value):
    assert rejected_field(Emergency, EMERGENCY | {field: value}) == field


def test_emergency_requires_a_position():
    data = {k: v for k, v in EMERGENCY.items() if k != "patient_lat"}
    assert rejected_field(Emergency, data) == "patient_lat"


def test_emergency_outside_the_covered_area_is_still_valid():
    """Sousse : la zone couverte dépend de la carte, pas de la définition d'une urgence"""
    assert Emergency(**EMERGENCY | {"patient_lat": 35.83, "patient_lon": 10.64}).patient_lat == 35.83


@pytest.mark.parametrize(("field", "value"), [
    ("id", ""),
    ("lat", 91),
    ("lon", -181),
    ("status", "waiting"),
])
def test_ambulance_rejects_invalid_data(field, value):
    assert rejected_field(Ambulance, AMBULANCE | {field: value}) == field


@pytest.mark.parametrize(("field", "value"), [
    ("emergency_id", None),
    ("ambulance_id", ""),
    ("eta_minutes", -1),
    ("eta_minutes", math.inf),
])
def test_assignment_rejects_invalid_data(field, value):
    assert rejected_field(Assignment, ASSIGNMENT | {field: value}) == field


def test_assignment_accepts_an_ambulance_already_on_the_spot():
    assert Assignment(**ASSIGNMENT | {"eta_minutes": 0}).eta_minutes == 0


@pytest.mark.parametrize(("model", "data", "field", "value"), [
    (Emergency, EMERGENCY, "triage_score", 1),
    (Ambulance, AMBULANCE, "lat", 0),
    (Assignment, ASSIGNMENT, "eta_minutes", 0),
])
def test_models_cannot_be_changed_after_validation(model, data, field, value):
    with pytest.raises(ValidationError):
        setattr(model(**data), field, value)


def test_emergency_types_match_the_triage_table():
    assert set(EmergencyType) == set(URGENCY_LEVELS)


def test_ambulance_statuses_match_the_store():
    assert set(AmbulanceStatus) == set(store.STATUS_LABELS) - {"waiting"}


def test_stations_from_the_store_become_ambulances():
    ambulances = [
        Ambulance(id=a["id"], lat=a["lat"], lon=a["lon"], status=a["status"])
        for a in store.list_ambulances()
    ]
    assert {a.status for a in ambulances} == {AmbulanceStatus.AVAILABLE}
