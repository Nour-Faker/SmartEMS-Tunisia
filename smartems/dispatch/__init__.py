"""Politiques de dispatch : quelle ambulance envoyer à quelle urgence."""
from smartems.dispatch.greedy import GreedyPolicy
from smartems.dispatch.policy import DispatchPolicy

__all__ = ["DispatchPolicy", "GreedyPolicy"]
