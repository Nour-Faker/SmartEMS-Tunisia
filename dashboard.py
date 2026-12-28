from datetime import UTC, datetime

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

import store
from dispatcher import assign_waiting, current_decision, dispatch_missions
from emergency_generator import EMERGENCY_TYPES, generate_emergencies
from map_loader import load_tunis_map
from router import calculate_route, distance_km, is_covered
from smartems.config import (
    ASSUMED_DISTANCE_KM,
    DEFAULT_PATIENT,
    HOSPITALS,
    MAP_CENTER,
    MAX_LEVEL,
    MAX_WAIT_MINUTES,
    REFRESH_SECONDS,
    STATIONS,
)
from traffic import traffic_level
from triage_scorer import calculate_triage_score

st.set_page_config(page_title="SmartEMS Tunisia", page_icon="🚑", layout="wide")
st.title("🚑 SmartEMS Tunisia")
st.subheader("Système de Dispatch Intelligent pour Urgences Médicales")

ACTION_LABELS = {
    "dispatch": "Ambulance envoyée",
    "waiting": "En attente",
    "notify_clinic": "Clinique alertée",
    "notify_family": "Famille notifiée",
}

# ---- SESSION STATE ----
if "decision" not in st.session_state:
    st.session_state.decision = None
if "score" not in st.session_state:
    st.session_state.score = None
if "route_coords" not in st.session_state:
    st.session_state.route_coords = None
if "df" not in st.session_state:
    st.session_state.df = None
if "patient_lat" not in st.session_state:
    st.session_state.patient_lat = DEFAULT_PATIENT[0]
if "patient_lon" not in st.session_state:
    st.session_state.patient_lon = DEFAULT_PATIENT[1]
if "amb_chosen_id" not in st.session_state:
    st.session_state.amb_chosen_id = None
if "multiple_results" not in st.session_state:
    st.session_state.multiple_results = []
if "multiple_routes" not in st.session_state:
    st.session_state.multiple_routes = []

ambulances = store.list_ambulances()

# ---- SIDEBAR ----
st.sidebar.title("🚨 Simuler une Alerte")
emergency_type = st.sidebar.selectbox("Type d'urgence", EMERGENCY_TYPES)
patient_lat = st.sidebar.number_input("Latitude patient", value=DEFAULT_PATIENT[0], format="%.5f")
patient_lon = st.sidebar.number_input("Longitude patient", value=DEFAULT_PATIENT[1], format="%.5f")
if "hour" not in st.session_state:
    st.session_state.hour = datetime.now().hour
hour = st.sidebar.slider("Heure de la journée", 0, 23, key="hour", format="%dh")
st.sidebar.caption(traffic_level(hour)["label"])
simulate = st.sidebar.button("🚨 Lancer l'alerte")

st.sidebar.markdown("---")
st.sidebar.subheader("🔄 Simulation Multiple")
n_emergencies = st.sidebar.slider("Nombre d'urgences", 2, 5, 3)
simulate_multiple = st.sidebar.button("🔄 Simuler plusieurs urgences")

st.sidebar.markdown("---")
if st.sidebar.button("♻️ Réinitialiser la démo", help="Termine toutes les missions en cours"):
    store.reset()
    ambulances = store.list_ambulances()
    st.session_state.decision = None
    st.session_state.route_coords = None
    st.session_state.multiple_results = []
    st.session_state.multiple_routes = []

# ---- LOGIQUE ALERTE SIMPLE ----
if simulate and not is_covered(load_tunis_map(), patient_lat, patient_lon):
    simulate = False
    st.session_state.decision = None
    st.error("📍 Position hors de la zone couverte (Grand Tunis) : aucune ambulance envoyée. Vérifiez les coordonnées.")

if simulate:
    st.session_state.route_coords = None
    st.session_state.df = None
    st.session_state.amb_chosen_id = None
    st.session_state.multiple_results = []
    st.session_state.multiple_routes = []

    G = load_tunis_map()
    triage = calculate_triage_score(emergency_type, distance_km=ASSUMED_DISTANCE_KM)
    score = triage["score"]

    alert = {
        "emergency_type": emergency_type,
        "triage_score": score,
        "patient_lat": patient_lat,
        "patient_lon": patient_lon,
        "hour": hour
    }

    [(_, decision)] = dispatch_missions(G, [alert])

    st.session_state.score = score
    st.session_state.decision = decision
    st.session_state.patient_lat = patient_lat
    st.session_state.patient_lon = patient_lon

    if decision["action"] == "dispatch":
        amb_chosen = next(a for a in ambulances if a["id"] == decision["ambulance_id"])
        st.session_state.amb_chosen_id = decision["ambulance_id"]

        data = []
        for amb in ambulances:
            route_info = calculate_route(G, amb["lat"], amb["lon"], patient_lat, patient_lon, hour=hour)
            dist = distance_km(amb["lat"], amb["lon"], patient_lat, patient_lon)
            eta = route_info["travel_time_minutes"] if route_info else "N/A"
            is_best = "✅ Choisie" if amb["id"] == decision["ambulance_id"] else store.STATUS_LABELS[amb["status"]]
            data.append({
                "Ambulance": amb["id"],
                "Distance (km)": dist,
                "ETA (minutes)": eta,
                "Statut": is_best
            })
        st.session_state.df = pd.DataFrame(data)

        route_info = calculate_route(G, amb_chosen["lat"], amb_chosen["lon"], patient_lat, patient_lon, hour=hour)
        if route_info:
            st.session_state.route_coords = [
                (G.nodes[n]["y"], G.nodes[n]["x"]) for n in route_info["route"]
            ]

# ---- LOGIQUE SIMULATION MULTIPLE ----
if simulate_multiple:
    st.session_state.decision = None
    st.session_state.route_coords = None

    G = load_tunis_map()
    emergencies = generate_emergencies(n_emergencies)

    st.session_state.multiple_results = []
    st.session_state.multiple_routes = []

    alerts = [
        {
            "emergency_type": emg["type"],
            "triage_score": calculate_triage_score(emg["type"], distance_km=ASSUMED_DISTANCE_KM)["score"],
            "patient_lat": emg["lat"],
            "patient_lon": emg["lon"],
            "hour": hour,
            "emergency": emg
        }
        for emg in emergencies
    ]

    for alert, decision in dispatch_missions(G, alerts):
        emg = alert["emergency"]
        score = alert["triage_score"]

        st.session_state.multiple_results.append({
            "id": emg["id"],
            "zone": emg["zone"],
            "type": emg["type"],
            "score": score,
            "action": decision["action"],
            "mission_id": decision.get("mission_id"),
            "ambulance": decision.get("ambulance_id", "N/A"),
            "eta": decision.get("eta_minutes", "N/A"),
            "lat": emg["lat"],
            "lon": emg["lon"]
        })

        if decision["action"] == "dispatch":
            amb_chosen = next(a for a in ambulances if a["id"] == decision["ambulance_id"])
            route_info = calculate_route(
                G,
                amb_chosen["lat"], amb_chosen["lon"],
                emg["lat"], emg["lon"],
                hour=hour
            )
            if route_info:
                coords = [
                    (G.nodes[n]["y"], G.nodes[n]["x"])
                    for n in route_info["route"]
                ]
                st.session_state.multiple_routes.append({
                    "coords": coords,
                    "emg_id": emg["id"],
                    "ambulance_id": decision["ambulance_id"],
                    "color": "red" if score == MAX_LEVEL else "orange"
                })

# ---- SUIVI EN DIRECT ----
ambulances = store.list_ambulances()
missions = store.active_missions()
waiting = store.waiting_missions()

# N'affiche rien : surveille seulement, puis redessine la page si quelque chose
# a changé
@st.fragment(run_every=REFRESH_SECONDS)
def watch_missions(displayed):
    # Filet de sécurité : normalement le chauffeur qui se libère sert déjà la liste
    if store.waiting_missions() and len(store.active_missions()) < len(STATIONS):
        assign_waiting(load_tunis_map())
    if (store.active_missions(), store.waiting_missions(), store.list_ambulances()) != displayed:
        st.rerun()

watch_missions((missions, waiting, ambulances))

if waiting:
    st.subheader(f"⏳ Liste d'attente ({len(waiting)})")
    st.caption(
        "La prochaine ambulance libre part automatiquement vers le premier de la liste. "
        f"Après {MAX_WAIT_MINUTES} min d'attente, un patient passe en priorité maximale."
    )
    st.dataframe(pd.DataFrame([
        {
            "Ordre": i,
            "Mission": m["id"],
            "Type": m["emergency_type"],
            "Score": f"{m['triage_score']}/5",
            "Priorité": "⏫ Attente trop longue" if m["overdue"] else "Selon le score",
            "Depuis": datetime.fromisoformat(m["created_at"]).replace(tzinfo=UTC)
                      .astimezone().strftime("%H:%M")
        }
        for i, m in enumerate(waiting, start=1)
    ]), use_container_width=True, hide_index=True)

st.subheader("📡 Missions en cours")
if missions:
    st.dataframe(pd.DataFrame([
        {
            "Mission": m["id"],
            "Ambulance": m["ambulance_id"],
            "Statut": store.STATUS_LABELS[m["status"]],
            "Type": m["emergency_type"],
            "Score": f"{m['triage_score']}/5",
            "Destination": m["hospital"] or "Patient",
            "ETA (min)": m["eta_minutes"]
        }
        for m in missions
    ]), use_container_width=True, hide_index=True)
else:
    st.info("Aucune mission en cours : toutes les ambulances sont disponibles.")

# Les routes ne restent affichées que pendant le trajet vers le patient
en_route = {a["id"] for a in ambulances if a["status"] == "en_route"}
single_route = st.session_state.route_coords if st.session_state.amb_chosen_id in en_route else None
multiple_routes = [r for r in st.session_state.multiple_routes if r["ambulance_id"] in en_route]

# ---- AFFICHAGE MÉTRIQUES ALERTE SIMPLE ----
if st.session_state.decision:
    decision = st.session_state.decision
    if decision["action"] == "waiting":  # une ambulance a pu être envoyée depuis
        decision = current_decision(decision["mission_id"])
    score = st.session_state.score

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("🎯 Score Triage", f"{score}/5")
    with col2:
        if decision["action"] == "dispatch":
            st.metric("🚑 Ambulance", decision["ambulance_id"])
        else:
            st.metric("ℹ️ Action", ACTION_LABELS[decision["action"]])
    with col3:
        if decision["action"] == "dispatch":
            st.metric("⏱️ Temps d'arrivée", f"{decision['eta_minutes']} min")
    with col4:
        # Seulement pendant le trajet : ensuite l'ambulance n'est plus à son point de départ
        if decision["action"] == "dispatch" and decision["ambulance_id"] in en_route:
            amb_chosen = next(a for a in ambulances if a["id"] == decision["ambulance_id"])
            distance = distance_km(
                amb_chosen["lat"], amb_chosen["lon"],
                st.session_state.patient_lat, st.session_state.patient_lon
            )
            st.metric("📍 Distance", f"{distance} km")

    if decision["action"] == "dispatch" and st.session_state.df is not None:
        st.subheader("📊 Comparaison des ambulances")
        st.dataframe(st.session_state.df, use_container_width=True)
        st.success(f"✅ {decision['ambulance_id']} dispatché → ETA : {decision['eta_minutes']} minutes")
    elif decision["action"] == "notify_family":
        st.info("ℹ️ Niveau faible → Famille notifiée uniquement")
    elif decision["action"] == "notify_clinic":
        st.warning("⚠️ Niveau 3 → Clinique proche alertée")
    elif decision["action"] == "waiting":
        st.warning("⏳ Toutes les ambulances sont occupées : patient ajouté à la liste d'attente.")
    elif decision["action"] == "dispatch":
        st.success(
            f"✅ {decision['ambulance_id']} envoyée au patient qui attendait "
            f"→ ETA : {decision['eta_minutes']} minutes"
        )

# ---- AFFICHAGE SIMULATION MULTIPLE ----
if st.session_state.multiple_results:
    st.subheader("🔄 Résultats Simulation Multiple")
    data = []
    for r in st.session_state.multiple_results:
        if r["action"] == "waiting":
            now = current_decision(r["mission_id"])
            r = {**r, "action": now["action"], "ambulance": now.get("ambulance_id", "N/A"),
                 "eta": now.get("eta_minutes", "N/A")}
        data.append({
            "ID": r["id"],
            "Zone": r["zone"],
            "Type": r["type"],
            "Score": f"{r['score']}/5",
            "Ambulance": r["ambulance"],
            "ETA (min)": r["eta"],
            "Action": ACTION_LABELS[r["action"]]
        })
    df_multi = pd.DataFrame(data)
    st.dataframe(df_multi, use_container_width=True)

# ---- CARTE ----
m = folium.Map(location=MAP_CENTER, zoom_start=13)

for i, amb in enumerate(ambulances):
    # Décale les ambulances garées au même hôpital, pour les voir toutes
    same_place = sum((a["lat"], a["lon"]) == (amb["lat"], amb["lon"]) for a in ambulances[:i])
    folium.Marker(
        location=[amb["lat"], amb["lon"] + 0.002 * same_place],
        z_index_offset=1000,
        popup=f"{amb['id']} — {store.STATUS_LABELS[amb['status']]}",
        icon=folium.Icon(color="blue" if amb["status"] == "available" else "gray", icon="plus-sign")
    ).add_to(m)

for hop in HOSPITALS:
    folium.Marker(
        location=[hop["lat"], hop["lon"]],
        popup=f"🏥 {hop['name']}",
        icon=folium.Icon(color="green", icon="heart")
    ).add_to(m)

# Patient alerte simple
if not st.session_state.multiple_results:
    folium.Marker(
        location=[st.session_state.patient_lat, st.session_state.patient_lon],
        popup="🔴 Patient",
        icon=folium.Icon(color="red", icon="user")
    ).add_to(m)

if single_route:
    folium.PolyLine(
        single_route,
        color="red", weight=5, opacity=0.8,
        tooltip="Route optimale"
    ).add_to(m)

# Patients simulation multiple
colors = ["red", "orange", "purple", "darkred", "pink"]
for i, r in enumerate(st.session_state.multiple_results):
    folium.Marker(
        location=[r["lat"], r["lon"]],
        popup=f"🔴 {r['id']} - {r['type']} - Score {r['score']}/5",
        icon=folium.Icon(color=colors[i % len(colors)], icon="user")
    ).add_to(m)

for route in multiple_routes:
    folium.PolyLine(
        route["coords"],
        color=route["color"],
        weight=4, opacity=0.8,
        tooltip=route["emg_id"]
    ).add_to(m)

# Zoome sur les routes affichées
visible_points = list(single_route or [])
for route in multiple_routes:
    visible_points += route["coords"]
visible_points += [(r["lat"], r["lon"]) for r in st.session_state.multiple_results]
if visible_points:
    m.fit_bounds(folium.PolyLine(visible_points).get_bounds())

st_folium(m, use_container_width=True, height=600, returned_objects=[])
