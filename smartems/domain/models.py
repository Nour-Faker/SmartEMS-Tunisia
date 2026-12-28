"""
Modèles validés : une donnée invalide est refusée dès la création de l'objet,
pas plus tard dans le calcul d'un trajet.

Ils ne vérifient que ce qui est vrai partout. Savoir si un lieu est couvert
dépend de la carte (router.is_covered).
"""
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from smartems.config import MAX_LEVEL, MIN_LEVEL

Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
# strict : True ou "5" ne sont pas des scores
TriageScore = Annotated[int, Field(ge=MIN_LEVEL, le=MAX_LEVEL, strict=True)]
Hour = Annotated[int, Field(ge=0, le=23, strict=True)]
Minutes = Annotated[float, Field(ge=0, allow_inf_nan=False)]
AmbulanceId = Annotated[str, Field(min_length=1)]


class EmergencyType(StrEnum):
    CARDIAC_ARREST = "cardiac_arrest"
    STROKE = "stroke"
    SEVERE_ACCIDENT = "severe_accident"
    RESPIRATORY = "respiratory"
    MINOR_ACCIDENT = "minor_accident"
    FALL = "fall"
    GENERAL = "general"


class AmbulanceStatus(StrEnum):
    AVAILABLE = "available"
    EN_ROUTE = "en_route"
    ON_SCENE = "on_scene"
    TO_HOSPITAL = "to_hospital"
    AT_HOSPITAL = "at_hospital"


class DomainModel(BaseModel):
    """Non modifiable après validation ; un champ inconnu est une erreur, pas ignoré"""
    model_config = ConfigDict(frozen=True, extra="forbid")


class Emergency(DomainModel):
    id: int | None = None  # None tant que l'urgence n'est pas enregistrée
    emergency_type: EmergencyType
    triage_score: TriageScore
    patient_lat: Latitude
    patient_lon: Longitude
    hour: Hour | None = None  # None : trafic fluide
    waiting_minutes: Minutes = 0  # attente au moment de la décision


class Ambulance(DomainModel):
    id: AmbulanceId
    lat: Latitude
    lon: Longitude
    status: AmbulanceStatus


class Assignment(DomainModel):
    """Décision : cette ambulance va vers cette urgence"""
    emergency_id: int
    ambulance_id: AmbulanceId
    eta_minutes: Minutes
