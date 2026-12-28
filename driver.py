import folium
import streamlit as st
from streamlit_folium import st_folium

import store
from dispatcher import assign_waiting
from hospitals import choose_hospital, get_hospital
from map_loader import load_tunis_map
from router import calculate_route, crossroads_near_middle, edge_ahead, reroute
from smartems.config import HOSPITALS, MAP_CENTER, REFRESH_SECONDS, STATIONS
from traffic import traffic_level

st.set_page_config(page_title="SmartEMS - Chauffeur", page_icon="🚑", layout="wide")


# ---- SESSION STATE ----
defaults = {
    "logged_in": False,
    "ambulance_id": None,
    "leg": None,
    "driver_route": None,
    "driver_route_coords": None,
    "original_route_coords": None,
    "rerouted": False,
    "obstacle_type": None,
    "blocked_edges_log": [],
    "simulated_position": None,
    "transfer_notice": None,
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ==============================
# 🔐 PAGE LOGIN
# ==============================
if not st.session_state.logged_in:
    st.title("🚑 SmartEMS Tunisia — Interface Chauffeur")
    st.markdown("---")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("### 🔐 Connexion Chauffeur")
        st.markdown("Entrez votre numéro d'ambulance pour accéder à votre interface.")

        amb_choice = st.selectbox(
            "Numéro d'ambulance",
            [s["id"] for s in STATIONS],
            index=0
        )

        password = st.text_input("Code d'accès", type="password", placeholder="Entrez votre code")

        # Code simple par ambulance
        CODES = {
            "AMB-01": "1111",
            "AMB-02": "2222",
            "AMB-03": "3333",
        }

        login_btn = st.button("🔓 Se connecter", use_container_width=True)

        if login_btn:
            if password == CODES[amb_choice]:
                st.session_state.logged_in = True
                st.session_state.ambulance_id = amb_choice
                st.success(f"✅ Connecté en tant que {amb_choice}")
                st.rerun()
            else:
                st.error("❌ Code incorrect. Réessayez.")

        st.markdown("---")
        st.markdown("""
            <div style='text-align:center; color:#a0a8c0; font-size:0.85em;'>
            Codes de test : AMB-01 → 1111 | AMB-02 → 2222 | AMB-03 → 3333
            </div>
        """, unsafe_allow_html=True)

# ==============================
# 🚑 INTERFACE CHAUFFEUR
# ==============================
else:
    amb_id = st.session_state.ambulance_id
    amb_data = next(a for a in store.list_ambulances() if a["id"] == amb_id)

    # Header
    col_title, col_logout = st.columns([5, 1])
    with col_title:
        st.title(f"🚑 Interface Chauffeur — {amb_id}")
    with col_logout:
        if st.button("🚪 Déconnexion"):
            for k in defaults:
                st.session_state[k] = defaults[k]
            st.rerun()

    st.markdown(f"**Chauffeur :** {amb_data['driver']} | **Ambulance :** {amb_id}")
    st.markdown("---")

    mission = store.active_mission(amb_id)

    # ---- SUIVI EN DIRECT ----
    @st.fragment(run_every=REFRESH_SECONDS)
    def watch_mission(displayed):
        # Nouvelle mission, transfert ou réinitialisation par le dispatcher
        if store.active_mission(amb_id) != displayed:
            st.rerun()

    watch_mission(mission)

    if st.session_state.transfer_notice:
        st.error(st.session_state.transfer_notice)

    # ---- NOUVELLE ÉTAPE : CALCUL DE LA ROUTE ----
    # Deux trajets par mission : position actuelle -> patient, puis patient -> hôpital
    moving = bool(mission) and mission["status"] in ("en_route", "to_hospital")
    hour = mission["hour"] if mission else None
    patient = (mission["patient_lat"], mission["patient_lon"]) if mission else None
    origin, destination = (amb_data["lat"], amb_data["lon"]), patient
    if mission and mission["status"] == "to_hospital":
        hospital = get_hospital(mission["hospital"])
        origin, destination = patient, (hospital["lat"], hospital["lon"])

    leg = (mission["id"], mission["status"]) if mission else None
    if leg != st.session_state.leg:
        previous = st.session_state.leg
        same_mission = bool(leg and previous and leg[0] == previous[0])
        # Les routes bloquées signalées restent bloquées pendant toute la mission
        blocked = st.session_state.blocked_edges_log if same_mission else []
        for k in defaults:
            if k not in ("logged_in", "ambulance_id", "transfer_notice"):
                st.session_state[k] = defaults[k]
        st.session_state.leg = leg
        st.session_state.blocked_edges_log = blocked
        if mission:
            st.session_state.transfer_notice = None

        if moving:
            G = load_tunis_map()
            route_info = calculate_route(G, *origin, *destination, blocked, hour)
            if route_info:
                coords = [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in route_info["route"]]
                st.session_state.driver_route = route_info
                st.session_state.driver_route_coords = coords
                st.session_state.original_route_coords = coords
                position = G.nodes[crossroads_near_middle(G, route_info["route"])]
                st.session_state.simulated_position = (position["y"], position["x"])
        st.rerun()

    # ---- SIDEBAR ----
    st.sidebar.title(f"🚑 {amb_id}")
    st.sidebar.markdown(f"**Chauffeur :** {amb_data['driver']}")
    st.sidebar.markdown("---")

    report_obstacle = False
    if moving:
        st.sidebar.subheader("🚧 Signaler un problème")
        obstacle_type = st.sidebar.selectbox("Type d'obstacle", [
            "Route bloquée",
            "Accident sur la route",
            "Travaux",
            "Embouteillage sévère",
            "Route inondée"
        ])

        # Pas de GPS dans la démo : l'ambulance est placée à un carrefour vers mi-parcours
        if st.session_state.simulated_position:
            st.session_state.cur_lat, st.session_state.cur_lon = st.session_state.simulated_position
            st.session_state.simulated_position = None
        st.session_state.setdefault("cur_lat", amb_data["lat"])
        st.session_state.setdefault("cur_lon", amb_data["lon"])

        current_lat = st.sidebar.number_input("Ma position actuelle (Lat)", key="cur_lat", format="%.5f")
        current_lon = st.sidebar.number_input("Ma position actuelle (Lon)", key="cur_lon", format="%.5f")

        report_obstacle = st.sidebar.button("🚨 Signaler et Recalculer")

    # ---- REROUTAGE + FALLBACK ----
    if report_obstacle and st.session_state.driver_route:
        G = load_tunis_map()

        # Bloque le tronçon juste devant l'ambulance, pas tout le carrefour
        blocked_edge = edge_ahead(
            G, st.session_state.driver_route["route"], current_lat, current_lon
        )
        if blocked_edge:
            st.session_state.blocked_edges_log.append(blocked_edge)

        new_route = reroute(
            G,
            current_lat, current_lon,
            *destination,
            blocked_edges=st.session_state.blocked_edges_log,
            hour=hour
        )

        if new_route:
            # ✅ Route alternative trouvée
            st.session_state.driver_route = new_route
            st.session_state.driver_route_coords = [
                (G.nodes[n]["y"], G.nodes[n]["x"]) for n in new_route["route"]
            ]
            st.session_state.rerouted = True
            st.session_state.obstacle_type = obstacle_type
            store.update_eta(mission["id"], new_route["travel_time_minutes"])
            st.rerun()

        # ❌ Patient à bord : jamais de transfert, on cherche un autre hôpital
        if mission["status"] == "to_hospital":
            choice = choose_hospital(
                G, current_lat, current_lon, mission["emergency_type"],
                st.session_state.blocked_edges_log, hour
            )
            if choice:
                other_hospital, route = choice
                st.session_state.driver_route = route
                st.session_state.driver_route_coords = [
                    (G.nodes[n]["y"], G.nodes[n]["x"]) for n in route["route"]
                ]
                st.session_state.rerouted = True
                st.session_state.obstacle_type = obstacle_type
                store.change_hospital(mission["id"], other_hospital["name"], route["travel_time_minutes"])
                st.rerun()
            st.error("❌ Aucun hôpital accessible ! Contactez le dispatcher.")
            st.stop()

        # ❌ Aucune route → transfère la mission à l'ambulance libre la plus rapide
        candidates = []
        for other in store.list_ambulances():
            if other["status"] != "available":
                continue
            route = calculate_route(
                G,
                other["lat"], other["lon"],
                mission["patient_lat"], mission["patient_lon"],
                blocked_edges=st.session_state.blocked_edges_log,
                hour=hour
            )
            if route:
                candidates.append((route["travel_time_minutes"], other["id"]))

        for eta, other_id in sorted(candidates):
            if store.reassign_mission(
                mission["id"], amb_id, (current_lat, current_lon), other_id, eta
            ):
                st.session_state.transfer_notice = (
                    f"🚨 Aucune route disponible pour {amb_id} ! "
                    f"→ Mission transférée à **{other_id}** (ETA : {eta} min)"
                )
                st.rerun()

        st.error("❌ Aucune route et aucune autre ambulance disponible ! Contactez le dispatcher.")

    # ---- AFFICHAGE STATUT ----
    if not mission:
        st.info("🟢 Disponible — en attente d'une mission du dispatcher...")
        if store.is_away(amb_data):
            st.caption("Retournez à la base. Une nouvelle mission peut arriver en chemin.")
            if st.button("🏠 De retour à la base", use_container_width=True):
                store.return_to_base(amb_id)
                st.rerun()
    else:
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("🚨 Urgence", mission["emergency_type"])
        with col2:
            st.metric("🎯 Priorité", f"{mission['triage_score']}/5")
        with col3:
            if moving:
                st.metric("⏱️ ETA", f"{mission['eta_minutes']} min")
            else:
                st.metric("📍 Statut", store.STATUS_LABELS[mission["status"]])

        if moving and hour is not None:
            st.caption(f"{traffic_level(hour)['label']} ({hour}h)")

        if mission["hospital"]:
            st.markdown(f"### 🏥 Destination : {mission['hospital']}")

        if moving:
            if not st.session_state.driver_route:
                st.error("❌ Aucune route trouvée vers cette destination. Contactez le dispatcher.")
            elif st.session_state.rerouted:
                st.warning(
                    f"🚧 Obstacle : **{st.session_state.obstacle_type}** "
                    f"→ Nouvelle route calculée automatiquement !"
                )
            elif mission["status"] == "to_hospital":
                st.success("✅ Patient à bord — suivez la route vers l'hôpital !")
            else:
                st.success("✅ Nouvelle mission — suivez la route optimale !")

        next_step = {
            "en_route": "🩺 Je suis sur place",
            "on_scene": "🚨 Patient à bord, choisir l'hôpital",
            "to_hospital": "🏥 Arrivé à l'hôpital",
            "at_hospital": "✅ Mission terminée",
        }[mission["status"]]
        if st.button(next_step, type="primary", use_container_width=True):
            if mission["status"] != "on_scene":
                store.advance_mission(mission["id"], mission["status"])
                if mission["status"] == "at_hospital":
                    # Ambulance libre : elle part vers le patient en attente le plus urgent
                    assign_waiting(load_tunis_map())
                st.rerun()
            choice = choose_hospital(
                load_tunis_map(), *patient, mission["emergency_type"],
                st.session_state.blocked_edges_log, hour
            )
            if choice:
                chosen, route = choice
                store.start_transport(mission["id"], chosen["name"], route["travel_time_minutes"])
                st.rerun()
            st.error("❌ Aucun hôpital accessible ! Contactez le dispatcher.")

    # ---- CARTE ----
    m = folium.Map(location=MAP_CENTER, zoom_start=13)

    folium.Marker(
        location=[amb_data["lat"], amb_data["lon"]],
        popup=f"🚑 {amb_id}",
        icon=folium.Icon(color="blue", icon="plus-sign"),
        z_index_offset=1000  # reste visible devant l'hôpital où elle attend
    ).add_to(m)

    if mission:
        folium.Marker(
            location=[mission["patient_lat"], mission["patient_lon"]],
            popup="🔴 Patient",
            icon=folium.Icon(color="red", icon="user")
        ).add_to(m)

    for h in HOSPITALS:
        is_destination = bool(mission) and mission["hospital"] == h["name"]
        folium.Marker(
            location=[h["lat"], h["lon"]],
            popup=f"🏥 {h['name']}",
            icon=folium.Icon(color="darkgreen" if is_destination else "lightgreen", icon="heart")
        ).add_to(m)

    if moving and st.session_state.driver_route_coords:
        # Route originale en pointillés
        if st.session_state.rerouted:
            folium.PolyLine(
                st.session_state.original_route_coords,
                color="black",
                weight=4,
                opacity=0.8,
                tooltip="❌ Route originale bloquée",
                dash_array="10"
            ).add_to(m)

        folium.PolyLine(
            st.session_state.driver_route_coords,
            color="orange" if st.session_state.rerouted else "red",
            weight=6,
            opacity=0.9,
            tooltip="🔄 Nouvelle route" if st.session_state.rerouted else "📍 Route optimale"
        ).add_to(m)

        # Zoome sur la route affichée
        points = st.session_state.driver_route_coords + st.session_state.original_route_coords
        m.fit_bounds(folium.PolyLine(points).get_bounds())

    st_folium(m, use_container_width=True, height=600, returned_objects=[])
