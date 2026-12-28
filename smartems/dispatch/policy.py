from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence

from smartems.domain import Ambulance, Assignment, Emergency

# Minutes de trajet, ou None si aucune route. Une fonction plutôt qu'un tableau :
# l'application ne calcule que les trajets demandés, la simulation lit les siens
TravelMinutes = Callable[[Ambulance, Emergency], float | None]


class DispatchPolicy(ABC):
    """Règle qui choisit quelle ambulance envoyer à quelle urgence"""

    @abstractmethod
    def assign(
        self,
        emergencies: Sequence[Emergency],
        ambulances: Sequence[Ambulance],
        travel_minutes: TravelMinutes,
    ) -> list[Assignment]:
        """
        emergencies : patients qui ont tous besoin d'une ambulance.
        Une ambulance et une urgence apparaissent au plus une fois dans le résultat ;
        une urgence absente du résultat continue d'attendre.
        La politique ne modifie rien : l'appelant applique ses décisions.
        """
