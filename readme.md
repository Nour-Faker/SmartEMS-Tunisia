# 🚑 SmartEMS Tunisia
### Système Intelligent de Dispatch et Routage des Urgences Médicales
> Humanovators 2.0 Hackathon — Challenge 1 : Dynamic Vehicle Routing for EMS

---

## 🎯 Problème
Les services d'urgence en Tunisie souffrent de :
- Coordination manuelle sans algorithme de routage
- Pas de réoptimisation en temps réel
- Temps de réponse élevés aux heures de pointe

## 💡 Solution
SmartEMS Tunisia est un système intelligent qui :
- Reçoit des alertes simulées et leur donne une priorité de 1 à 5
- Dispatche automatiquement la meilleure ambulance
- Met les patients en liste d'attente si tout est occupé : le plus urgent reçoit la prochaine ambulance libre
- Fait passer en priorité maximale un patient qui attend depuis 30 minutes
- Tient compte de la position de l'ambulance : elle peut repartir directement de l'hôpital
- Calcule la route optimale avec l'algorithme de Dijkstra
- Rereoute dynamiquement en cas d'obstacle
- Change d'ambulance si aucune route n'est disponible

## 🏗️ Architecture
SmartEMS-Tunisia/
├── smartems/config.py     # Tous les réglages, avec leur source
├── smartems/dispatch/     # Politiques de dispatch (pas encore utilisées par l'application)
├── smartems/domain/       # Modèles validés (pas encore utilisés par l'application)
├── map_loader.py          # Carte réelle du Grand Tunis (OSMnx)
├── router.py              # Algorithme de Dijkstra + reroutage dynamique
├── triage_scorer.py       # Score de priorité 1 à 5
├── dispatcher.py          # Sélection meilleure ambulance
├── store.py               # État partagé dispatcher/chauffeurs (SQLite)
├── traffic.py             # Trafic selon l'heure
├── hospitals.py           # Hôpitaux et choix de la destination
├── emergency_generator.py # Simulation multiple urgences
├── start.py               # Démarrage avec la carte déjà chargée
├── main.py                # Chef d'orchestre
├── dashboard.py           # Interface dispatcher
├── driver.py              # Interface chauffeur
├── benchmark.py           # Comparaison avec la méthode simple
└── home.py                # Page d'accueil

## ⚙️ Installation
py -m pip install -r requirements.txt

## 🚀 Lancement
# Recommandé : charge la carte avant d'ouvrir le navigateur (donne accès aux deux interfaces)
py start.py

# Dashboard dispatcher
py -m streamlit run dashboard.py --server.port 8501

# Interface chauffeur
py -m streamlit run driver.py --server.port 8502

## 📈 Résultats
Simulation avec 3 ambulances : la priorité aux plus urgents fait gagner 3 à 4 minutes aux patients critiques,
mais certains patients de niveau 4 attendent alors très longtemps. La limite de 30 minutes les protège et réduit ce gain à environ 1 minute.
Méthode, contreparties et limites : [results/README.md](results/README.md)

## ✅ Tests
py -m pytest
py -m ruff check .

GitHub Actions relance ces deux vérifications à chaque push.

## 🛠️ Stack Technique
| Outil | Rôle |
|---|---|
| OSMnx | Carte réelle de Tunis |
| NetworkX | Algorithme de Dijkstra |
| Streamlit | Interface web |
| Folium | Carte interactive |
| Pandas | Traitement données |

## 👥 Équipe
Humanovators 2.0 — ENSIT IEEE Student Branch# SmartEMS-Tunisia-
