"""
État partagé entre le dispatcher et les chauffeurs (SQLite).

Une ambulance est occupée si, et seulement si, elle a une mission active :
son statut n'est donc jamais stocké séparément.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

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

# Patient en attente : status = waiting, sans ambulance ni ETA
# eta_minutes : temps de trajet de l'étape en cours (patient, puis hôpital)
SCHEMA_VERSION = 4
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
    """Missions, la plus urgente d'abord puis la plus ancienne"""
    with _connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM missions WHERE {condition} ORDER BY triage_score DESC, id", values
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
    """Ambulances avec leur statut : 'available' ou l'étape de leur mission"""
    status = {m["ambulance_id"]: m["status"] for m in active_missions()}
    return [{**s, "status": status.get(s["id"], "available")} for s in STATIONS]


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
    (double clic, réinitialisation...).
    """
    with _connect() as conn:
        return conn.execute(
            "UPDATE missions SET status = ? WHERE id = ? AND status = ?",
            (NEXT_STATUS[current_status], mission_id, current_status),
        ).rowcount == 1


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


def reassign_mission(mission_id, ambulance_id, eta_minutes):
    """Transfère la mission. Retourne False si l'autre ambulance vient d'être prise"""
    try:
        with _connect() as conn:
            return conn.execute(
                "UPDATE missions SET ambulance_id = ?, eta_minutes = ?"
                " WHERE id = ? AND status = 'en_route'",
                (ambulance_id, eta_minutes, mission_id),
            ).rowcount == 1
    except sqlite3.IntegrityError:
        return False


def reset():
    """Remet la démo à zéro"""
    with _connect() as conn:
        conn.execute("DELETE FROM missions")
