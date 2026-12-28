from datetime import datetime

from dispatcher import dispatch
from map_loader import load_tunis_map
from smartems.config import ASSUMED_DISTANCE_KM, DEFAULT_PATIENT, STATIONS
from triage_scorer import calculate_triage_score

# Ambulances de la démo (positions supposées, voir smartems/config.py)
ambulances = [{**station, "status": "available"} for station in STATIONS]

def handle_alert(emergency_type, patient_lat, patient_lon):
    print(f"\n🚨 ALERTE REÇUE : {emergency_type}")

    # Charge la carte
    G = load_tunis_map()

    # Score de triage
    triage = calculate_triage_score(emergency_type, ASSUMED_DISTANCE_KM)
    print(f"📊 Score triage : {triage['score']}/5 → {triage['action']}")

    # Dispatch
    alert = {
        "emergency_type": emergency_type,
        "triage_score": triage["score"],
        "patient_lat": patient_lat,
        "patient_lon": patient_lon,
        "hour": datetime.now().hour
    }

    decision = dispatch(G, ambulances, alert)

    if decision["action"] == "dispatch":
        print(f"🚑 {decision['ambulance_id']} dispatché")
        print(f"⏱️  ETA : {decision['eta_minutes']} minutes")
    else:
        print(f"ℹ️  Action : {decision['action']}")

    return decision

# Test
if __name__ == "__main__":
    handle_alert(
    emergency_type="cardiac_arrest",
    patient_lat=DEFAULT_PATIENT[0],
    patient_lon=DEFAULT_PATIENT[1]
)
