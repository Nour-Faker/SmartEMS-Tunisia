"""
Démarre SmartEMS avec la carte et les bibliothèques déjà chargées : la première
page s'ouvre sans attente.

Lancer : py start.py          (port 8500)
         py start.py 8600     (autre port)
"""
import socket
import sys
from pathlib import Path


def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "8500"
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex(("127.0.0.1", int(port))) == 0:
            sys.exit(f"Le port {port} est déjà utilisé : arrêtez l'autre application (Ctrl+C) ou changez de port.")

    print("Chargement de la carte du Grand Tunis...", flush=True)
    # Streamlit tourne dans ce même processus : ses pages réutilisent ce qui est chargé ici
    import folium  # noqa: F401
    import pandas  # noqa: F401

    from map_loader import load_tunis_map
    from router import calculate_route
    from smartems.config import STATIONS
    calculate_route(load_tunis_map(), STATIONS[0]["lat"], STATIONS[0]["lon"],
                    STATIONS[1]["lat"], STATIONS[1]["lon"])

    from streamlit.web import cli
    sys.argv = ["streamlit", "run", str(Path(__file__).resolve().parent / "home.py"),
                "--server.port", port]
    sys.exit(cli.main())


if __name__ == "__main__":
    main()
