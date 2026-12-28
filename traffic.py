"""Trafic selon l'heure de la journée (coefficients supposés : smartems/config.py)"""
from smartems.config import DENSE_HOURS, RUSH_HOURS, TRAFFIC_LEVELS


def traffic_level(hour):
    """hour = None : trafic fluide"""
    if hour is None:
        return TRAFFIC_LEVELS["fluide"]
    if hour in RUSH_HOURS:
        return TRAFFIC_LEVELS["pointe"]
    if hour in DENSE_HOURS:
        return TRAFFIC_LEVELS["dense"]
    return TRAFFIC_LEVELS["fluide"]
