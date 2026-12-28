from datetime import UTC, datetime

import store
from router import calculate_route
from smartems.config import AMBULANCE_LEVEL, CLINIC_LEVEL
from smartems.dispatch import GreedyPolicy
from smartems.domain import Ambulance, Emergency

# Règle de choix de l'application ; la simulation (benchmark.py) utilise la même
POLICY = GreedyPolicy()


def _emergency(alert, **details):
    """Vérifie l'alerte : ValidationError si une valeur est impossible"""
    return Emergency(
        emergency_type=alert["emergency_type"], triage_score=alert["triage_score"],
        patient_lat=alert["patient_lat"], patient_lon=alert["patient_lon"],
        hour=alert.get("hour"), **details
    )


def _waiting_minutes(mission):
    # created_at : heure UTC, à la seconde
    now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    return max(0, (now - datetime.fromisoformat(mission["created_at"])).total_seconds() / 60)


def _choose(G, emergencies, ambulances):
    """Décisions de la politique, avec les temps de trajet réels"""
    def travel_minutes(ambulance, emergency):
        route = calculate_route(
            G, ambulance.lat, ambulance.lon,
            emergency.patient_lat, emergency.patient_lon, hour=emergency.hour
        )
        return route["travel_time_seconds"] / 60 if route else None

    fleet = [Ambulance(id=a["id"], lat=a["lat"], lon=a["lon"], status=a["status"]) for a in ambulances]
    return POLICY.assign(emergencies, fleet, travel_minutes)


def dispatch(G, ambulances, alert):
    """
    Décision pour une seule alerte, sans liste d'attente ni base de données.
    L'ambulance choisie est marquée occupée dans la liste reçue.
    """
    score = alert["triage_score"]

    # Niveaux 1-2 : pas de dispatch
    if score < CLINIC_LEVEL:
        return {"action": "notify_family", "ambulance": None}

    # Niveau 3 : clinique seulement
    if score < AMBULANCE_LEVEL:
        return {"action": "notify_clinic", "ambulance": None}

    # Niveaux 4-5 : dispatch ambulance
    for decision in _choose(G, [_emergency(alert, id=0)], ambulances):
        next(a for a in ambulances if a["id"] == decision.ambulance_id)["status"] = "en_route"
        return {
            "action": "dispatch",
            "ambulance_id": decision.ambulance_id,
            "eta_minutes": round(decision.eta_minutes, 2)
        }

    return {"action": "no_ambulance_available", "ambulance": None}

def assign_waiting(G):
    """Envoie les ambulances libres aux patients en attente, selon la politique"""
    while True:
        free = [a for a in store.list_ambulances() if a["status"] == "available"]
        if not free:
            return
        emergencies = [
            _emergency(m, id=m["id"], waiting_minutes=_waiting_minutes(m))
            for m in store.waiting_missions()
        ]
        for d in _choose(G, emergencies, free):
            if not store.assign_mission(d.emergency_id, d.ambulance_id, round(d.eta_minutes, 2)):
                break  # une autre page vient d'agir : on relit l'état
        else:
            return

def current_decision(mission_id):
    """État actuel d'une alerte grave : ambulance envoyée, ou patient en attente"""
    mission = store.get_mission(mission_id)
    if mission is None or mission["status"] == "waiting":
        return {"action": "waiting", "mission_id": mission_id}
    return {
        "action": "dispatch",
        "mission_id": mission_id,
        "ambulance_id": mission["ambulance_id"],
        "eta_minutes": mission["eta_minutes"]
    }

def dispatch_missions(G, alerts):
    """
    Traite les alertes, la plus urgente d'abord. Les alertes graves passent toutes
    par la liste d'attente : un patient qui attend déjà n'est jamais doublé par un
    patient moins urgent.
    Retourne une liste de (alerte, décision) dans l'ordre de traitement.
    Une alerte invalide lève ValidationError avant tout enregistrement.
    """
    for alert in alerts:
        _emergency(alert)
    ordered = sorted(alerts, key=lambda a: a["triage_score"], reverse=True)
    queued = [
        store.create_mission(None, alert, None) if alert["triage_score"] >= AMBULANCE_LEVEL else None
        for alert in ordered
    ]
    assign_waiting(G)
    return [
        (alert, current_decision(mission_id) if mission_id else dispatch(G, [], alert))
        for alert, mission_id in zip(ordered, queued, strict=True)
    ]
