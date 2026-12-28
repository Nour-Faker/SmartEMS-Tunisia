"""Choix de l'hôpital de destination (liste et spécialités : smartems/config.py)"""
from router import calculate_route
from smartems.config import HOSPITALS


def get_hospital(name):
    return next(h for h in HOSPITALS if h["name"] == name)

def choose_hospital(G, lat, lon, emergency_type, blocked_edges=(), hour=None):
    """
    Hôpital adapté le plus rapide à atteindre ; à défaut, le plus rapide tout court.
    Retourne (hôpital, route) ou None si aucun n'est accessible.
    """
    suitable = [h for h in HOSPITALS if emergency_type in h["treats"]]
    others = [h for h in HOSPITALS if emergency_type not in h["treats"]]
    for group in (suitable, others):
        options = []
        for hospital in group:
            route = calculate_route(
                G, lat, lon, hospital["lat"], hospital["lon"], blocked_edges, hour
            )
            if route:
                options.append((hospital, route))
        if options:
            return min(options, key=lambda option: option[1]["travel_time_seconds"])
    return None
