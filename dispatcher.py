import store
from router import calculate_route
from smartems.config import AMBULANCE_LEVEL, CLINIC_LEVEL


def find_best_ambulance(G, ambulances, patient_lat, patient_lon, hour=None):
    """
    Choisit la meilleure ambulance disponible
    Critère : temps de trajet réel (pas distance à vol d'oiseau)
    """
    best = None
    best_time = float("inf")

    for amb in ambulances:
        # Ignore les ambulances occupées
        if amb["status"] != "available":
            continue

        # Calcule le temps de trajet réel
        route_info = calculate_route(
            G,
            amb["lat"], amb["lon"],
            patient_lat, patient_lon,
            hour=hour
        )

        if route_info and route_info["travel_time_seconds"] < best_time:
            best_time = route_info["travel_time_seconds"]
            best = {
                "ambulance": amb,
                "route": route_info["route"],
                "eta_minutes": route_info["travel_time_minutes"]
            }

    return best

def dispatch(G, ambulances, alert):
    """
    Fonction principale de dispatch
    Reçoit une alerte et retourne la décision
    """
    score = alert["triage_score"]

    # Niveaux 1-2 : pas de dispatch
    if score < CLINIC_LEVEL:
        return {"action": "notify_family", "ambulance": None}

    # Niveau 3 : clinique seulement
    if score < AMBULANCE_LEVEL:
        return {"action": "notify_clinic", "ambulance": None}

    # Niveaux 4-5 : dispatch ambulance
    result = find_best_ambulance(
        G,
        ambulances,
        alert["patient_lat"],
        alert["patient_lon"],
        alert.get("hour")
    )

    if result:
        result["ambulance"]["status"] = "dispatched"
        return {
            "action": "dispatch",
            "ambulance_id": result["ambulance"]["id"],
            "eta_minutes": result["eta_minutes"],
            "route": result["route"]
        }

    return {"action": "no_ambulance_available", "ambulance": None}

def assign_waiting(G):
    """Envoie les ambulances libres aux patients en attente, le plus urgent d'abord"""
    while True:
        free = [a for a in store.list_ambulances() if a["status"] == "available"]
        for mission in store.waiting_missions():
            if not free:
                return
            best = find_best_ambulance(
                G, free, mission["patient_lat"], mission["patient_lon"], mission["hour"]
            )
            if best is None:
                continue
            if not store.assign_mission(mission["id"], best["ambulance"]["id"], best["eta_minutes"]):
                break  # une autre page vient d'agir : on relit l'état
            free.remove(best["ambulance"])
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
    """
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
