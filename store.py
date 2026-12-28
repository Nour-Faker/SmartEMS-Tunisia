"""
État partagé entre le dispatcher et les chauffeurs (SQLite).

Une ambulance est occupée si, et seulement si, elle a une mission active :
son statut n'est donc jamais stocké séparément.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from hospitals import get_hospital

# Positions supposées pour la démo, pas les vraies bases du SAMU
STATIONS = [
    {"id": "AMB-01", "driver": "Chauffeur 1", "lat": 36.8190, "lon": 10.1658},
    {"id": "AMB-02", "driver": "Chauffeur 2", "lat": 36.8500, "lon": 10.1900},
    {"id": "AMB-03", "driver": "Chauffeur 3", "lat": 36.8000, "lon": 10.1800},
]

# Étapes confirmées par le chauffeur. on_scene -> to_hospital passe par
# start_transport, car il faut choisir un hôpital.
NEXT_STATUS = {
    "en_route": "on_scene",
    "to_hospital": "at_hospital",
    "at_hospital": "completed",
}

STATUS_LABELS = {
    "available": "🟢 Disponible",
    "waiting": "⏳ En attente",
    "en_route": "🚑 En route",
    "on_scene": "🩺 Sur place",
    "to_hospital": "🚨 Vers l'hôpital",
    "at_hospital": "🏥 À l'hôpital",
}

# Au-delà, un patient en attente passe au niveau de priorité maximal, pour ne pas
# être doublé sans fin. Durée supposée : à fixer avec des médecins.
MAX_WAIT_MINUTES = 30

# Patient en attente : status = waiting, sans ambulance ni ETA
# eta_minutes : temps de trajet de l'étape en cours (patient, puis hôpital)
SCHEMA_VERSION = 5
CREATE_MISSIONS = """
CREATE TABLE missions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ambulance_id   TEXT,
    emergency_type TEXT NOT NULL,
    triage_score   INTEGER NOT NULL,
    patient_lat    REAL NOT NULL,
    patient_lon    REAL NOT NULL,
    eta_minutes    REAL,
    status         TEXT NOT NULL DEFAULT 'en_route'
                   CHECK (status IN ('waiting', 'en_route', 'on_scene', 'to_hospital',
                                     'at_hospital', 'completed')),
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    hospital       TEXT,
    hour           INTEGER
)
"""
# Dernière position connue ; absente = l'ambulance est encore à sa base
CREATE_POSITIONS = """
CREATE TABLE IF NOT EXISTS positions (
    ambulance_id TEXT PRIMARY KEY,
    lat          REAL NOT NULL,
    lon          REAL NOT NULL
)
"""
# Interdit deux missions actives pour la même ambulance
CREATE_INDEX = """
CREATE UNIQUE INDEX one_active_mission
    ON missions (ambulance_id) WHERE status != 'completed'
"""


def _version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _prepare(conn):
    """Crée la base, ou met à jour une ancienne version sans perdre ses missions"""
    if _version(conn) == SCHEMA_VERSION:
        return
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if _version(conn) == SCHEMA_VERSION:  # une autre page vient de le faire
            return
        old = [row["name"] for row in conn.execute("PRAGMA table_info(missions)")]
        if old:
            conn.execute("DROP INDEX IF EXISTS one_active_mission")
            conn.execute("ALTER TABLE missions RENAME TO missions_old")
        conn.execute(CREATE_MISSIONS)
        conn.execute(CREATE_INDEX)
        conn.execute(CREATE_POSITIONS)
        if old:
            columns = ", ".join(old)
            conn.execute(f"INSERT INTO missions ({columns}) SELECT {columns} FROM missions_old")
            conn.execute("DROP TABLE missions_old")
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


@contextmanager
def _connect():
    default = Path(__file__).resolve().parent / "data" / "smartems.db"
    path = Path(os.environ.get("SMARTEMS_DB", default))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        _prepare(conn)
        with conn:
            yield conn
    finally:
        conn.close()


def _missions(condition, *values):
    """
    Missions, la plus urgente d'abord puis la plus ancienne.
    overdue = 1 si le patient attend depuis trop longtemps : il passe au niveau 5.
    """
    with _connect() as conn:
        rows = conn.execute(
            "SELECT *, (status = 'waiting' AND created_at <= datetime('now', ?)) AS overdue"
            f" FROM missions WHERE {condition}"
            " ORDER BY CASE WHEN overdue THEN 5 ELSE triage_score END DESC, id",
            (f"-{MAX_WAIT_MINUTES} minutes", *values),
        )
        return [dict(r) for r in rows]


def active_missions():
    """Missions confiées à une ambulance et non terminées"""
    return _missions("status NOT IN ('waiting', 'completed')")


def waiting_missions():
    """Patients qui attendent une ambulance, dans l'ordre où ils seront servis"""
    return _missions("status = 'waiting'")


def get_mission(mission_id):
    return next(iter(_missions("id = ?", mission_id)), None)


def active_mission(ambulance_id):
    return next((m for m in active_missions() if m["ambulance_id"] == ambulance_id), None)


def list_ambulances():
    """
    Ambulances avec leur dernière position connue et leur statut : 'available'
    ou l'étape de leur mission. Après une mission, elles
    partent de l'hôpital, jusqu'à ce que le chauffeur confirme le retour à la base.
    """
    status = {m["ambulance_id"]: m["status"] for m in active_missions()}
    with _connect() as conn:
        positions = {
            row["ambulance_id"]: {"lat": row["lat"], "lon": row["lon"]}
            for row in conn.execute("SELECT * FROM positions")
        }
    return [
        {**s, **positions.get(s["id"], {}), "status": status.get(s["id"], "available")}
        for s in STATIONS
    ]


def _set_position(conn, ambulance_id, lat, lon):
    conn.execute("INSERT OR REPLACE INTO positions VALUES (?, ?, ?)", (ambulance_id, lat, lon))


def is_away(ambulance):
    """Vrai si l'ambulance n'est pas à sa base"""
    base = next(s for s in STATIONS if s["id"] == ambulance["id"])
    return (ambulance["lat"], ambulance["lon"]) != (base["lat"], base["lon"])


def return_to_base(ambulance_id):
    """Sans effet si une mission vient d'être confiée à l'ambulance"""
    with _connect() as conn:
        conn.execute(
            "DELETE FROM positions WHERE ambulance_id = ? AND NOT EXISTS"
            " (SELECT 1 FROM missions WHERE ambulance_id = ? AND status != 'completed')",
            (ambulance_id, ambulance_id),
        )


def create_mission(ambulance_id, alert, eta_minutes):
    """
    Retourne l'id de la mission, ou None si l'ambulance vient d'être prise.
    ambulance_id = None : le patient rejoint la liste d'attente.
    """
    status = "en_route" if ambulance_id else "waiting"
    try:
        with _connect() as conn:
            return conn.execute(
                "INSERT INTO missions (ambulance_id, emergency_type, triage_score,"
                " patient_lat, patient_lon, eta_minutes, hour, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (ambulance_id, alert["emergency_type"], alert["triage_score"],
                 alert["patient_lat"], alert["patient_lon"], eta_minutes,
                 alert.get("hour"), status),
            ).lastrowid
    except sqlite3.IntegrityError:
        return None


def assign_mission(mission_id, ambulance_id, eta_minutes):
    """
    Confie un patient en attente à une ambulance. Retourne False si le patient
    ou l'ambulance vient d'être pris par une autre page.
    """
    try:
        with _connect() as conn:
            return conn.execute(
                "UPDATE missions SET ambulance_id = ?, eta_minutes = ?, status = 'en_route'"
                " WHERE id = ? AND status = 'waiting'",
                (ambulance_id, eta_minutes, mission_id),
            ).rowcount == 1
    except sqlite3.IntegrityError:
        return False


def advance_mission(mission_id, current_status):
    """
    Passe à l'étape suivante. Retourne False si la mission a changé entre-temps
    (double clic, réinitialisation...). Une arrivée met à jour la position.
    """
    with _connect() as conn:
        changed = conn.execute(
            "UPDATE missions SET status = ? WHERE id = ? AND status = ?",
            (NEXT_STATUS[current_status], mission_id, current_status),
        ).rowcount == 1
        if changed:
            m = conn.execute("SELECT * FROM missions WHERE id = ?", (mission_id,)).fetchone()
            if current_status == "en_route":
                _set_position(conn, m["ambulance_id"], m["patient_lat"], m["patient_lon"])
            elif current_status == "to_hospital":
                hospital = get_hospital(m["hospital"])
                _set_position(conn, m["ambulance_id"], hospital["lat"], hospital["lon"])
        return changed


def start_transport(mission_id, hospital, eta_minutes):
    """Patient à bord : départ vers l'hôpital choisi"""
    with _connect() as conn:
        return conn.execute(
            "UPDATE missions SET status = 'to_hospital', hospital = ?, eta_minutes = ?"
            " WHERE id = ? AND status = 'on_scene'",
            (hospital, eta_minutes, mission_id),
        ).rowcount == 1


def change_hospital(mission_id, hospital, eta_minutes):
    with _connect() as conn:
        conn.execute(
            "UPDATE missions SET hospital = ?, eta_minutes = ?"
            " WHERE id = ? AND status = 'to_hospital'",
            (hospital, eta_minutes, mission_id),
        )


def update_eta(mission_id, eta_minutes):
    with _connect() as conn:
        conn.execute("UPDATE missions SET eta_minutes = ? WHERE id = ?", (eta_minutes, mission_id))


def reassign_mission(mission_id, from_ambulance, position, ambulance_id, eta_minutes):
    """
    Transfère la mission. Retourne False si l'autre ambulance vient d'être prise.
    position : endroit (lat, lon) où from_ambulance est bloquée.
    """
    try:
        with _connect() as conn:
            changed = conn.execute(
                "UPDATE missions SET ambulance_id = ?, eta_minutes = ?"
                " WHERE id = ? AND ambulance_id = ? AND status = 'en_route'",
                (ambulance_id, eta_minutes, mission_id, from_ambulance),
            ).rowcount == 1
            if changed:
                _set_position(conn, from_ambulance, *position)
            return changed
    except sqlite3.IntegrityError:
        return False


def reset():
    """Remet la démo à zéro"""
    with _connect() as conn:
        conn.execute("DELETE FROM missions")
        conn.execute("DELETE FROM positions")
