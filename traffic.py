"""
Trafic selon l'heure de la journée.

Les coefficients sont des hypothèses de démo, pas des mesures : à remplacer
par de vraies données de trafic. Ils multiplient les temps de trajet, plus
fortement sur les grands axes que dans les petites rues.
"""
LEVELS = {
    "fluide": {"label": "🟢 Trafic fluide", "major": 1.0, "minor": 1.0},
    "dense": {"label": "🟠 Trafic dense", "major": 1.3, "minor": 1.1},
    "pointe": {"label": "🔴 Heure de pointe", "major": 1.8, "minor": 1.3},
}

def traffic_level(hour):
    """hour = None : trafic fluide"""
    if hour is None:
        return LEVELS["fluide"]
    if 7 <= hour <= 9 or 17 <= hour <= 19:
        return LEVELS["pointe"]
    if 10 <= hour <= 16:
        return LEVELS["dense"]
    return LEVELS["fluide"]
