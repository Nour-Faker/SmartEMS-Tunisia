from smartems.config import FAR_PATIENT_KM, MAX_LEVEL, UNKNOWN_TYPE_LEVEL, URGENCY_LEVELS


def calculate_triage_score(emergency_type, distance_km):
    """
    Calcule un score de priorité de 1 à 5
    Prend en compte : type et distance. Le trafic n'y change rien :
    il agit sur le temps de trajet (voir traffic.py)
    """
    # Score de base selon type
    base_score = URGENCY_LEVELS.get(emergency_type, UNKNOWN_TYPE_LEVEL)

    # Bonus si patient loin (risque accru)
    distance_bonus = 1 if distance_km > FAR_PATIENT_KM else 0

    final_score = min(MAX_LEVEL, base_score + distance_bonus)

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
