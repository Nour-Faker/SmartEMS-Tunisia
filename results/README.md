# SmartEMS comparé à la méthode simple

![Compromis entre patients critiques et patients urgents](benchmark.png)

**Avec 3 ambulances, faire passer les plus urgents d'abord aide les patients critiques, mais a un prix :**

- **Sans limite d'attente**, les patients critiques gagnent 3,3 minutes en moyenne (16,6 au lieu de 19,9).
  Mais 1 patient de niveau 4 sur 100 attend plus de 3 heures, contre environ 1 h 35 avec la méthode simple.
- **Avec la limite de 30 minutes utilisée par l'application**, ces attentes extrêmes disparaissent,
  mais le gain des patients critiques tombe à 0,6 minute.

## Ce que la simulation montre
- **Le délai moyen, tous patients confondus, ne change pas** : la priorité répartit l'attente, elle ne la supprime pas.
- **Choisir l'ambulance par le trajet réel plutôt qu'à vol d'oiseau n'apporte pas de gain net** (moins de 0,1 minute).
- **Avec 6 ou 10 ambulances, les deux méthodes se valent.**
- **Ajouter des ambulances aide bien plus** : de 3 à 6, le délai moyen passe d'environ 20 à 6 minutes.

## Quelle limite d'attente choisir ?
Quatre tirages au hasard, 3 ambulances, 2 appels par heure :

| Limite | Gain moyen des patients critiques | Attente la plus longue au niveau 4 |
|---|---|---|
| 30 minutes (application) | 0,6 à 1,3 min | 124 à 148 min |
| 60 minutes | 1,4 à 3,1 min | 118 à 150 min |
| 90 minutes | 1,8 à 3,4 min | 139 à 158 min |
| Aucune | 3,3 à 4,4 min | 173 à 245 min |
| *Méthode simple* | *0* | *126 à 154 min* |

C'est un choix médical, pas informatique : il doit être fait avec des médecins (`MAX_WAIT_MINUTES` dans `store.py`).
Avec 1 appel par heure au lieu de 2, le gain est d'environ 0,1 minute dans tous les cas.

## Tableau complet

| Ambulances | Patients | SmartEMS | Simple : moyenne | SmartEMS : moyenne | Gain moyen (intervalle à 95 %) | Simple : 99e centile | SmartEMS : 99e centile |
|---|---|---|---|---|---|---|---|
| 3 | Niveau 5 | limite 30 min | 19,9 | 19,3 | +0,6 [+0,2 ; +0,9] | 108 | 108 |
| 3 | Niveau 5 | sans limite | 19,9 | 16,6 | +3,3 [+1,4 ; +6,3] | 108 | 63 |
| 3 | Niveau 4 | limite 30 min | 20,1 | 20,6 | -0,5 [-0,9 ; -0,2] | 96 | 96 |
| 3 | Niveau 4 | sans limite | 20,1 | 23,9 | -3,8 [-7,3 ; -1,4] | 96 | 185 |
| 3 | Tous | limite 30 min | 20,0 | 20,0 | 0,0 [-0,1 ; +0,2] | 102 | 102 |
| 3 | Tous | sans limite | 20,0 | 20,3 | -0,2 [-0,6 ; +0,1] | 102 | 121 |
| 6 | Niveau 5 | limite 30 min | 6,0 | 5,9 | +0,1 [0,0 ; +0,2] | 24 | 24 |
| 6 | Niveau 5 | sans limite | 6,0 | 5,9 | +0,1 [0,0 ; +0,2] | 24 | 24 |
| 6 | Niveau 4 | limite 30 min | 6,9 | 6,9 | 0,0 [-0,1 ; +0,1] | 25 | 27 |
| 6 | Niveau 4 | sans limite | 6,9 | 6,9 | 0,0 [-0,1 ; +0,1] | 25 | 27 |
| 6 | Tous | limite 30 min | 6,4 | 6,4 | 0,0 [0,0 ; +0,1] | 25 | 26 |
| 6 | Tous | sans limite | 6,4 | 6,4 | 0,0 [0,0 ; +0,1] | 25 | 26 |
| 10 | Niveau 5 | limite 30 min | 2,9 | 2,8 | +0,1 [0,0 ; +0,1] | 16 | 15 |
| 10 | Niveau 5 | sans limite | 2,9 | 2,8 | +0,1 [0,0 ; +0,1] | 16 | 15 |
| 10 | Niveau 4 | limite 30 min | 3,2 | 3,2 | 0,0 [0,0 ; +0,1] | 17 | 17 |
| 10 | Niveau 4 | sans limite | 3,2 | 3,2 | 0,0 [0,0 ; +0,1] | 17 | 17 |
| 10 | Tous | limite 30 min | 3,0 | 3,0 | 0,0 [0,0 ; +0,1] | 17 | 17 |
| 10 | Tous | sans limite | 3,0 | 3,0 | 0,0 [0,0 ; +0,1] | 17 | 17 |

Délais en minutes. Un gain négatif signifie une attente plus longue avec SmartEMS.
99e centile : 1 patient sur 100 attend plus longtemps que cette durée.

## Limites
- C'est une simulation, pas une mesure sur de vrais appels du SAMU.
- Hypothèses : 2 appels graves par heure, 15 minutes sur place, 20 minutes à l'hôpital, trafic, hôpitaux
  et autres réglages de `smartems/config.py`, emplacements supposés pour les bases 4 à 10.
- Une ambulance qui se libère part de l'hôpital si un patient attend. Sinon elle rentre à sa base ; un appel reçu
  en chemin est calculé depuis l'hôpital, comme dans l'application.
- L'application calcule le trafic à l'heure de l'alerte ; la simulation, à l'heure du départ.

## Changement par rapport à la première version
La première version annonçait 6,7 minutes de gain. Elle supposait que chaque ambulance rentrait à sa base avant
de repartir, même si un patient attendait, et n'avait pas de limite d'attente. Ces deux points sont corrigés ici.

## Refaire le calcul
```
py benchmark.py
py benchmark_chart.py
```
