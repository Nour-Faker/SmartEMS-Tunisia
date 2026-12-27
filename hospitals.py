"""
Hôpitaux et choix de la destination.

Positions : OpenStreetMap. Les spécialités sont une hypothèse de démo,
à faire valider par le SAMU avant tout usage réel.
"""
from router import calculate_route

GENERAL = {"cardiac_arrest", "respiratory", "severe_accident", "minor_accident", "fall", "general"}

HOSPITALS = [
    {"name": "Charles Nicolle", "lat": 36.80283, "lon": 10.16135, "treats": GENERAL},
    {"name": "La Rabta", "lat": 36.80230, "lon": 10.15503,
     "treats": {"cardiac_arrest", "respiratory", "general"}},
    {"name": "Mongi Slim", "lat": 36.86707, "lon": 10.29109, "treats": GENERAL},
    {"name": "Institut de Neurologie", "lat": 36.80103, "lon": 10.15829, "treats": {"stroke"}},
    {"name": "Traumatologie Ben Arous", "lat": 36.74734, "lon": 10.21418,
     "treats": {"severe_accident", "minor_accident", "fall"}},
]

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
