import os
import pickle
import time
from functools import lru_cache
from pathlib import Path

import osmnx as ox

MAP_FILE = Path(__file__).resolve().parent / "data" / "tunis_graph.pkl"

# Grand Tunis : ouest, sud, est, nord
GRAND_TUNIS = (10.05, 36.70, 10.36, 36.93)

# Grands axes, plus touchés par les embouteillages
MAJOR_ROADS = {"motorway", "trunk", "primary", "secondary"}

@lru_cache(maxsize=1)
def load_tunis_map():
    """Carte partagée par toutes les pages : ne jamais la modifier"""
    if not MAP_FILE.exists():
        build_map()
    with open(MAP_FILE, "rb") as f:
        return pickle.load(f)

def build_map(path=MAP_FILE, attempts=8):
    """Télécharge la carte par petites zones ; les zones déjà reçues restent en cache"""
    print("Téléchargement de la carte du Grand Tunis...", flush=True)
    ox.settings.max_query_area_size = 60_000_000  # m² par requête
    ox.settings.requests_timeout = 60
    for attempt in range(1, attempts + 1):
        try:
            G = ox.graph_from_bbox(GRAND_TUNIS, network_type="drive")
            break
        except OSError as error:  # erreurs réseau de requests
            if attempt == attempts:
                raise
            print(f"Connexion interrompue ({type(error).__name__}), nouvel essai...", flush=True)
            time.sleep(5)
    save_map(G, path)

def save_map(G, path=MAP_FILE):
    # Garde seulement les routes d'où l'on peut toujours aller et revenir
    G = ox.truncate.largest_component(G, strongly=True)
    G = ox.add_edge_travel_times(ox.add_edge_speeds(G))

    # Allège le fichier : positions, temps de trajet et grands axes suffisent
    for _, data in G.nodes(data=True):
        for key in data.keys() - {"x", "y"}:
            data.pop(key)
    for *_, data in G.edges(data=True):
        kinds = data.get("highway")
        kinds = kinds if isinstance(kinds, list) else [kinds]
        data["major"] = any(str(k).removesuffix("_link") in MAJOR_ROADS for k in kinds)
        for key in data.keys() - {"travel_time", "major"}:
            data.pop(key)

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(G, f, protocol=5)
    print(f"Carte enregistrée : {len(G)} carrefours", flush=True)

if __name__ == "__main__":
    build_map()
