"""
Tous les réglages du projet, avec leur source :

  [HYPOTHÈSE] supposé pour la démo, sans donnée réelle : à faire valider
  [OSM]       OpenStreetMap
  [CHOIX]     décision technique ou d'affichage, sans portée médicale

Aucune valeur ne vient du SAMU et aucune n'est validée médicalement.
"""

# ---- TRIAGE ----
# [HYPOTHÈSE] échelle de 1 à 5 propre au projet, pas une échelle médicale reconnue
MIN_LEVEL = 1
CLINIC_LEVEL = 3     # à ce niveau : clinique proche
AMBULANCE_LEVEL = 4  # à partir de ce niveau : ambulance
MAX_LEVEL = 5

# [HYPOTHÈSE] à fixer avec des médecins
URGENCY_LEVELS = {
    "cardiac_arrest": 5,
    "stroke": 5,
    "severe_accident": 4,
    "respiratory": 4,
    "minor_accident": 3,
    "fall": 2,
    "general": 1,
}
UNKNOWN_TYPE_LEVEL = 3

# [HYPOTHÈSE] au-delà de cette distance, le patient gagne un niveau
FAR_PATIENT_KM = 10
# [HYPOTHÈSE] distance utilisée pour tous les patients : la vraie n'est pas encore
# calculée, donc le bonus ci-dessus ne s'applique jamais dans l'application
ASSUMED_DISTANCE_KM = 5

# ---- LISTE D'ATTENTE ----
# [HYPOTHÈSE] au-delà, un patient passe au niveau maximal pour ne pas être doublé sans
# fin. À fixer avec des médecins ; effet d'autres durées : results/README.md
MAX_WAIT_MINUTES = 30

# ---- TRAFIC ----
# [HYPOTHÈSE] ni les coefficients ni les heures ne sont mesurés. Ils multiplient les
# temps de trajet, plus fortement sur les grands axes (major) que dans les petites rues
TRAFFIC_LEVELS = {
    "fluide": {"label": "🟢 Trafic fluide", "major": 1.0, "minor": 1.0},
    "dense": {"label": "🟠 Trafic dense", "major": 1.3, "minor": 1.1},
    "pointe": {"label": "🔴 Heure de pointe", "major": 1.8, "minor": 1.3},
}
RUSH_HOURS = (7, 8, 9, 17, 18, 19)
DENSE_HOURS = (10, 11, 12, 13, 14, 15, 16)

# ---- CARTE ET TRAJETS ----
# [CHOIX] Grand Tunis : ouest, sud, est, nord
MAP_BOUNDS = (10.05, 36.70, 10.36, 36.93)
# [OSM] types de routes considérés comme grands axes ; [HYPOTHÈSE] ce choix de types
MAJOR_ROADS = {"motorway", "trunk", "primary", "secondary"}
# [HYPOTHÈSE] secondes, pour un tronçon sans temps de trajet
DEFAULT_TRAVEL_TIME = 60
# [CHOIX] un patient plus loin que cela de toute route est hors de la zone couverte
COVERAGE_METERS = 1000

# ---- LIEUX ----
# [HYPOTHÈSE] positions supposées, pas les vraies bases du SAMU
STATIONS = [
    {"id": "AMB-01", "driver": "Chauffeur 1", "lat": 36.8190, "lon": 10.1658},
    {"id": "AMB-02", "driver": "Chauffeur 2", "lat": 36.8500, "lon": 10.1900},
    {"id": "AMB-03", "driver": "Chauffeur 3", "lat": 36.8000, "lon": 10.1800},
]

# [OSM] positions ; [HYPOTHÈSE] spécialités, à faire valider par le SAMU
GENERAL_HOSPITAL = set(URGENCY_LEVELS) - {"stroke"}
HOSPITALS = [
    {"name": "Charles Nicolle", "lat": 36.80283, "lon": 10.16135, "treats": GENERAL_HOSPITAL},
    {"name": "La Rabta", "lat": 36.80230, "lon": 10.15503,
     "treats": {"cardiac_arrest", "respiratory", "general"}},
    {"name": "Mongi Slim", "lat": 36.86707, "lon": 10.29109, "treats": GENERAL_HOSPITAL},
    {"name": "Institut de Neurologie", "lat": 36.80103, "lon": 10.15829, "treats": {"stroke"}},
    {"name": "Traumatologie Ben Arous", "lat": 36.74734, "lon": 10.21418,
     "treats": {"severe_accident", "minor_accident", "fall"}},
]

# [HYPOTHÈSE] zones des urgences simulées, positions approximatives. Elles ont toutes la
# même probabilité : la population réelle n'est pas prise en compte
TUNIS_ZONES = [
    {"name": "Centre Ville",    "lat": 36.8188, "lon": 10.1663},
    {"name": "Ariana",          "lat": 36.8625, "lon": 10.1956},
    {"name": "La Marsa",        "lat": 36.8878, "lon": 10.3247},
    {"name": "Ben Arous",       "lat": 36.7533, "lon": 10.2289},
    {"name": "Manouba",         "lat": 36.8100, "lon": 10.0969},
    {"name": "Bardo",           "lat": 36.8094, "lon": 10.1408},
    {"name": "El Menzah",       "lat": 36.8450, "lon": 10.1850},
    {"name": "La Soukra",       "lat": 36.8742, "lon": 10.2156},
]
ZONE_SPREAD = 0.01  # [HYPOTHÈSE] décalage maximal autour du centre, en degrés (environ 1 km)

# ---- SIMULATION (benchmark.py) ----
# [HYPOTHÈSE] activité et durées, sans données du SAMU
CALLS_PER_HOUR = 2       # appels graves (niveaux 4 et 5) dans tout le Grand Tunis
ON_SCENE_MINUTES = 15
HANDOVER_MINUTES = 20    # transmission du patient à l'hôpital
# [CHOIX] plan de l'expérience
DAYS = 30                # journées simulées, indépendantes
FLEETS = (3, 6, 10)
SEED = 2026

# ---- AFFICHAGE ----
# [CHOIX]
MAP_CENTER = (36.8188, 10.1663)
DEFAULT_PATIENT = (36.8350, 10.1900)
REFRESH_SECONDS = 3
