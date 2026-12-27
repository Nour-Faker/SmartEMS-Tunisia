import store
from router import calculate_route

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
    if score <= 2:
        return {"action": "notify_family", "ambulance": None}
    
    # Niveau 3 : clinique seulement
    if score == 3:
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

def dispatch_missions(G, alerts):
    """
    Traite les alertes, la plus urgente d'abord, et enregistre les missions
    pour que les chauffeurs les reçoivent.
    Retourne une liste de (alerte, décision) dans l'ordre de traitement.
    """
    results = []
    for alert in sorted(alerts, key=lambda a: a["triage_score"], reverse=True):
        while True:
            decision = dispatch(G, store.list_ambulances(), alert)
            if decision["action"] != "dispatch":
                break
            # None = ambulance prise par un autre dispatcher : on recommence
            if store.create_mission(decision["ambulance_id"], alert, decision["eta_minutes"]):
                break
        results.append((alert, decision))
    return results
