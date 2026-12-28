"""
Compare SmartEMS à la méthode simple (ambulance la plus proche à vol d'oiseau).

Les mêmes patients, heures et trafic sont soumis à chaque méthode :
  simple   : premier arrivé, premier servi ; ambulance la plus proche à vol d'oiseau
  trajet   : premier arrivé, premier servi ; ambulance au trajet réel le plus court
  strict   : patient le plus urgent d'abord ; ambulance au trajet réel le plus court
  smartems : comme strict, mais un patient qui attend trop longtemps passe au niveau 5
             (règle de l'application, voir store.MAX_WAIT_MINUTES)

Après une mission, l'ambulance part de l'hôpital si un patient attend ; sinon elle
rentre à sa base et reste disponible en chemin, comme dans l'application.

C'est une simulation : les hypothèses ci-dessous ne viennent pas de données du SAMU.

Lancer : py benchmark.py
"""
import heapq
import json
import random
from pathlib import Path

import numpy as np
import osmnx as ox
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from emergency_generator import TUNIS_ZONES
from hospitals import HOSPITALS
from map_loader import load_tunis_map
from store import MAX_WAIT_MINUTES, STATIONS
from traffic import LEVELS, traffic_level
from triage_scorer import URGENCY_LEVELS

# ---- HYPOTHÈSES ----
DAYS = 30                # journées simulées, indépendantes
CALLS_PER_HOUR = 2       # appels graves (niveaux 4 et 5) dans tout le Grand Tunis
ON_SCENE_MINUTES = 15
HANDOVER_MINUTES = 20    # transmission du patient à l'hôpital
FLEETS = (3, 6, 10)
SEED = 2026

METHODS = ("simple", "trajet", "strict", "smartems")
SEVERE = [t for t, level in URGENCY_LEVELS.items() if level >= 4]
# Les 3 bases de l'application, puis des bases supposées dans les autres zones
EXTRA_ZONES = ["La Marsa", "Ben Arous", "Manouba", "La Soukra", "Bardo", "Ariana", "Centre Ville"]
BASES = STATIONS + [
    {"id": f"AMB-{i:02}", **next(z for z in TUNIS_ZONES if z["name"] == name)}
    for i, name in enumerate(EXTRA_ZONES, start=4)
]


def generate_day(rng):
    """Appels d'une journée, avec des arrivées au hasard (processus de Poisson)"""
    calls, minute = [], 0
    while True:
        minute += rng.expovariate(CALLS_PER_HOUR / 60)
        if minute >= 24 * 60:
            return calls
        zone, kind = rng.choice(TUNIS_ZONES), rng.choice(SEVERE)
        calls.append({
            "minute": minute, "type": kind, "score": URGENCY_LEVELS[kind],
            "lat": zone["lat"] + rng.uniform(-0.01, 0.01),
            "lon": zone["lon"] + rng.uniform(-0.01, 0.01),
        })


class TravelTimes:
    """
    Temps de trajet en minutes, par niveau de trafic.
    to_patient : une ligne par point de départ possible (les bases, puis les hôpitaux).
    """

    def __init__(self, G, bases, calls, hospitals):
        nodes = {n: i for i, n in enumerate(G)}

        def snap(places):
            found = ox.distance.nearest_nodes(
                G, [p["lon"] for p in places], [p["lat"] for p in places])
            return [nodes[n] for n in found]

        base, call, hospital = snap(bases), snap(calls), snap(hospitals)
        self.to_patient, self.to_hospital, self.to_base = {}, {}, {}
        for level in LEVELS.values():
            best = {}
            for u, v, d in G.edges(data=True):
                key = nodes[u], nodes[v]
                time = d["travel_time"] * level["major" if d["major"] else "minor"] / 60
                best[key] = min(time, best.get(key, time))
            rows, cols = zip(*best, strict=True)
            graph = csr_matrix((list(best.values()), (rows, cols)), shape=(len(nodes),) * 2)
            label = level["label"]
            self.to_patient[label] = dijkstra(graph, indices=base + hospital)[:, call]
            self.to_hospital[label] = dijkstra(graph.T.tocsr(), indices=hospital)[:, call]
            self.to_base[label] = dijkstra(graph, indices=hospital)[:, base]


def simulate(calls, first_index, fleet, method, times, straight_line):
    """
    Une journée. Retourne le délai de réponse (attente + trajet) de chaque appel.
    first_index : position du premier appel du jour dans les tableaux de temps.
    """
    first_hospital = len(straight_line) - len(HOSPITALS)
    place = list(range(fleet))  # ligne de la position de chaque ambulance ; au départ, sa base
    trips = [0] * fleet  # nombre de missions, pour ignorer un retour à la base interrompu
    events = [(c["minute"], 0, i) for i, c in enumerate(calls)]
    heapq.heapify(events)
    free, waiting, response = set(range(fleet)), [], [None] * len(calls)
    while events:
        now, kind, item = heapq.heappop(events)
        if kind == 0:
            waiting.append(item)
        elif kind == 1:
            free.add(item)
        elif trips[item[0]] == item[1]:  # retour à la base terminé
            place[item[0]] = item[0]
        while free and waiting:
            def priority(i, now=now):
                overdue = method == "smartems" and now - calls[i]["minute"] >= MAX_WAIT_MINUTES
                level = 5 if overdue else calls[i]["score"]
                return (-level if method in ("strict", "smartems") else 0, i)

            patient = min(waiting, key=priority)
            waiting.remove(patient)
            column = first_index + patient
            label = traffic_level(int(now // 60) % 24)["label"]
            travel = times.to_patient[label][:, column]
            cost = straight_line[:, column] if method == "simple" else travel
            ambulance = min(free, key=lambda a: (cost[place[a]], a))
            free.remove(ambulance)
            minutes = travel[place[ambulance]]
            response[patient] = now + minutes - calls[patient]["minute"]

            suitable = [h for h, x in enumerate(HOSPITALS) if calls[patient]["type"] in x["treats"]]
            hospital = min(suitable, key=lambda h: times.to_hospital[label][h, column])
            place[ambulance] = first_hospital + hospital
            trips[ambulance] += 1
            back = (now + minutes + ON_SCENE_MINUTES
                    + times.to_hospital[label][hospital, column] + HANDOVER_MINUTES)
            heapq.heappush(events, (back, 1, ambulance))
        if kind == 1 and item in free:  # personne n'attend
            label = traffic_level(int(now // 60) % 24)["label"]
            home = now + times.to_base[label][place[item] - first_hospital, item]
            heapq.heappush(events, (home, 2, (item, trips[item])))
    return response


def summarize(days):
    """days : liste (par jour) de tableaux de délais"""
    values = np.concatenate(days)
    return {"mean": float(values.mean()), "p90": float(np.percentile(values, 90)),
            "p99": float(np.percentile(values, 99))}


def gain_interval(reference, other, rng):
    """
    Minutes gagnées en moyenne, avec un intervalle à 95 % (bootstrap par journée,
    car les appels d'une même journée ne sont pas indépendants)
    """
    gains = np.array([r.sum() - o.sum() for r, o in zip(reference, other, strict=True)])
    counts = np.array([len(r) for r in reference])
    draws = rng.integers(0, len(gains), (5000, len(gains)))
    samples = gains[draws].sum(axis=1) / counts[draws].sum(axis=1)
    low, high = np.percentile(samples, [2.5, 97.5])
    return {"mean": float(gains.sum() / counts.sum()), "low": float(low), "high": float(high)}


def run(G):
    rng = random.Random(SEED)
    days = [generate_day(rng) for _ in range(DAYS)]
    calls = [c for day in days for c in day]
    times = TravelTimes(G, BASES, calls, HOSPITALS)
    straight_line = np.array([
        ox.distance.great_circle(b["lat"], b["lon"],
                                 np.array([c["lat"] for c in calls]),
                                 np.array([c["lon"] for c in calls]))
        for b in BASES + HOSPITALS
    ])
    starts = np.cumsum([0] + [len(d) for d in days[:-1]])
    critical = [np.array([c["score"] == 5 for c in d]) for d in days]

    results = {
        "assumptions": {
            "days": DAYS, "calls": len(calls), "critical_calls": int(sum(c.sum() for c in critical)),
            "calls_per_hour": CALLS_PER_HOUR, "on_scene_minutes": ON_SCENE_MINUTES,
            "handover_minutes": HANDOVER_MINUTES, "max_wait_minutes": MAX_WAIT_MINUTES, "seed": SEED,
        },
        "fleets": {},
    }
    for fleet in FLEETS:
        response = {
            m: [np.array(simulate(d, s, fleet, m, times, straight_line)) for d, s in zip(days, starts, strict=True)]
            for m in METHODS
        }
        groups = {
            "all": response,
            "critical": {m: [r[c] for r, c in zip(response[m], critical, strict=True)] for m in METHODS},
            "level4": {m: [r[~c] for r, c in zip(response[m], critical, strict=True)] for m in METHODS},
        }
        results["fleets"][fleet] = {
            name: {
                **{m: summarize(group[m]) for m in METHODS},
                "gain": {m: gain_interval(group["simple"], group[m], np.random.default_rng(SEED))
                         for m in METHODS[1:]},
            }
            for name, group in groups.items()
        }
    return results


if __name__ == "__main__":
    results = run(load_tunis_map())
    path = Path(__file__).resolve().parent / "results" / "benchmark.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(results["assumptions"])
    for fleet, groups in results["fleets"].items():
        for name, r in groups.items():
            print(f"{fleet:>2} amb. {name:8}", *(
                f"{m}: moy {r[m]['mean']:.1f} p90 {r[m]['p90']:.1f} |" for m in METHODS),
                "gain", *(f"{m} {g['mean']:+.1f} [{g['low']:+.1f}, {g['high']:+.1f}]"
                          for m, g in r["gain"].items()))
