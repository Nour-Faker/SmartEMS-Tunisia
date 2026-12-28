from itertools import pairwise

import networkx as nx
import osmnx as ox

from smartems.config import COVERAGE_METERS, DEFAULT_TRAVEL_TIME
from traffic import traffic_level


def get_nearest_node(G, lat, lon):
    return ox.distance.nearest_nodes(G, lon, lat)

def distance_km(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau"""
    return round(ox.distance.great_circle(lat1, lon1, lat2, lon2) / 1000, 2)

def is_covered(G, lat, lon, max_meters=COVERAGE_METERS):
    """Faux si aucune route de la carte ne passe près de ce point"""
    node = G.nodes[get_nearest_node(G, lat, lon)]
    return ox.distance.great_circle(lat, lon, node["y"], node["x"]) <= max_meters

def _fastest_time(parallel_edges, traffic):
    """Temps du tronçon le plus rapide entre deux noeuds voisins, trafic compris"""
    return min(
        d.get("travel_time", DEFAULT_TRAVEL_TIME) * traffic["major" if d.get("major") else "minor"]
        for d in parallel_edges.values()
    )

def calculate_route(G, origin_lat, origin_lon, dest_lat, dest_lon, blocked_edges=(), hour=None):
    """
    Calcule la route la plus rapide entre deux points (algorithme de Dijkstra).
    Les edges bloqués sont ignorés dans les deux sens. Retourne None si aucune route.
    hour : heure de la journée (0-23) pour le trafic ; None = trafic fluide.
    """
    blocked = set(blocked_edges) | {(v, u) for u, v in blocked_edges}
    traffic = traffic_level(hour)
    origin_node = get_nearest_node(G, origin_lat, origin_lon)
    dest_node   = get_nearest_node(G, dest_lat, dest_lon)

    def weight(u, v, parallel_edges):
        # None = edge invisible pour NetworkX
        return None if (u, v) in blocked else _fastest_time(parallel_edges, traffic)

    try:
        route = nx.dijkstra_path(G, origin_node, dest_node, weight=weight)
    except nx.NetworkXNoPath:
        return None

    total_time = sum(_fastest_time(G[u][v], traffic) for u, v in pairwise(route))
    return {
        "route": route,
        "travel_time_seconds": total_time,
        "travel_time_minutes": round(total_time / 60, 2)
    }

def edge_ahead(G, route, lat, lon):
    """
    Tronçon de la route situé juste devant la position actuelle,
    ou None si l'ambulance est déjà à destination
    """
    distances = [
        ox.distance.great_circle(lat, lon, G.nodes[n]["y"], G.nodes[n]["x"])
        for n in route
    ]
    i = distances.index(min(distances))
    return (route[i], route[i + 1]) if i + 1 < len(route) else None

def crossroads_near_middle(G, route):
    """
    Noeud de la route le plus proche du milieu où un détour est possible.
    Sert à simuler la position de l'ambulance (pas de GPS dans la démo).
    """
    middle = (len(route) - 1) // 2
    candidates = [
        i for i in range(len(route) - 1)
        if len(set(G.successors(route[i])) - set(route[max(i - 1, 0):i])) >= 2
    ]
    return route[min(candidates, key=lambda i: abs(i - middle), default=middle)]

def reroute(G, current_lat, current_lon, dest_lat, dest_lon, blocked_edges=(), hour=None):
    """
    Recalcule une nouvelle route en évitant les edges bloqués
    """
    return calculate_route(G, current_lat, current_lon, dest_lat, dest_lon, blocked_edges, hour)
