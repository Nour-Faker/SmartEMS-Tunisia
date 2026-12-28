from smartems.config import MAX_LEVEL, MAX_WAIT_MINUTES
from smartems.dispatch.policy import DispatchPolicy
from smartems.domain import AmbulanceStatus, Assignment


class GreedyPolicy(DispatchPolicy):
    """
    Sert les patients un par un, le plus urgent d'abord puis celui qui attend depuis
    le plus longtemps. Chacun reçoit l'ambulance libre la plus rapide, sans regarder
    l'effet sur les suivants : le total des trajets n'est donc pas toujours minimal.

    max_wait_minutes : au-delà, un patient passe au niveau maximal.
    None = jamais ; 0 = premier arrivé, premier servi.
    cost(ambulance, urgence) : ce que l'on minimise ; par défaut, le temps de trajet.
    """

    def __init__(self, max_wait_minutes=MAX_WAIT_MINUTES, cost=None):
        self.max_wait_minutes = max_wait_minutes
        self.cost = cost

    def _priority(self, emergency):
        overdue = self.max_wait_minutes is not None and emergency.waiting_minutes >= self.max_wait_minutes
        level = MAX_LEVEL if overdue else emergency.triage_score
        return -level, -emergency.waiting_minutes

    def assign(self, emergencies, ambulances, travel_minutes):
        free = [a for a in ambulances if a.status == AmbulanceStatus.AVAILABLE]
        assignments = []
        for emergency in sorted(emergencies, key=self._priority):
            trips = [(self.cost(a, emergency) if self.cost else minutes, i, minutes)
                     for i, a in enumerate(free)
                     if (minutes := travel_minutes(a, emergency)) is not None]
            if not trips:
                continue
            _, i, minutes = min(trips)  # à égalité, la première de la liste
            assignments.append(Assignment(
                emergency_id=emergency.id, ambulance_id=free.pop(i).id, eta_minutes=minutes))
        return assignments
