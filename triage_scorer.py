# Mapping type urgence → niveau de base
URGENCY_LEVELS = {
    "cardiac_arrest": 5,
    "stroke": 5,
    "severe_accident": 4,
    "respiratory": 4,
    "minor_accident": 3,
    "fall": 2,
    "general": 1
}

def calculate_triage_score(emergency_type, distance_km):
    """
    Calcule un score de priorité de 1 à 5
    Prend en compte : type et distance. Le trafic n'y change rien :
    il agit sur le temps de trajet (voir traffic.py)
    """
    # Score de base selon type
    base_score = URGENCY_LEVELS.get(emergency_type, 3)
    
    # Bonus si patient loin (risque accru)
    distance_bonus = 1 if distance_km > 10 else 0
    
    final_score = min(5, base_score + distance_bonus)
    
    return {
        "score": final_score,
        "emergency_type": emergency_type,
        "action": get_action(final_score)
    }

def get_action(score):
    actions = {
        1: "Notifier famille uniquement",
        2: "Notifier famille uniquement",
        3: "Alerter clinique proche",
        4: "Dispatcher ambulance",
        5: "Dispatcher ambulance + pré-notifier hôpital"
    }
    return actions[score]