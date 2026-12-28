import random

from smartems.config import TUNIS_ZONES, URGENCY_LEVELS, ZONE_SPREAD

EMERGENCY_TYPES = list(URGENCY_LEVELS)

def generate_emergencies(n=3):
    """
    Génère n urgences aléatoires dans différentes zones de Tunis
    """
    emergencies = []
    zones = random.sample(TUNIS_ZONES, min(n, len(TUNIS_ZONES)))

    for i, zone in enumerate(zones):
        # Ajoute un petit décalage aléatoire pour varier les positions
        lat_offset = random.uniform(-ZONE_SPREAD, ZONE_SPREAD)
        lon_offset = random.uniform(-ZONE_SPREAD, ZONE_SPREAD)

        emergency = {
            "id": f"EMG-{i+1}",
            "type": random.choice(EMERGENCY_TYPES),
            "lat": zone["lat"] + lat_offset,
            "lon": zone["lon"] + lon_offset,
            "zone": zone["name"]
        }
        emergencies.append(emergency)

    return emergencies
