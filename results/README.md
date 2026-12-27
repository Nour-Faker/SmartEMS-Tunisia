# SmartEMS comparé à la méthode simple

![Délais moyens selon la méthode et le nombre d'ambulances](benchmark.png)

**Avec 3 ambulances, les patients critiques attendent en moyenne 6,7 minutes de moins** (19,3 au lieu de 26,0).
En contrepartie, les patients de niveau 4 attendent 6,1 minutes de plus. Le délai moyen, tous patients confondus, ne change pas.

## Ce que la simulation montre
- **Le gain vient de l'ordre de priorité** : servir le plus urgent d'abord quand toutes les ambulances sont occupées.
- **Choisir l'ambulance par le trajet réel plutôt qu'à vol d'oiseau n'apporte pas de gain mesurable** (moins de 0,1 minute).
- **Avec 6 ou 10 ambulances, les deux méthodes se valent** : presque personne n'attend.
- **Ajouter des ambulances aide bien plus** : de 3 à 6, le délai moyen passe d'environ 26 à 7 minutes.

| Ambulances | Patients | Simple : moyenne | SmartEMS : moyenne | Simple : 90e centile | SmartEMS : 90e centile | Gain moyen (intervalle à 95 %) |
|---|---|---|---|---|---|---|
| 3 | Niveau 5 | 26,0 | 19,3 | 63,3 | 44,2 | +6,7 [+3,3 ; +11,3] |
| 3 | Niveau 4 | 26,3 | 32,4 | 64,3 | 79,8 | -6,1 [-10,9 ; -2,9] |
| 3 | Tous | 26,2 | 25,9 | 63,9 | 57,2 | +0,2 [-0,1 ; +0,6] |
| 6 | Niveau 5 | 6,2 | 6,2 | 14,6 | 14,7 | 0,0 [0,0 ; +0,1] |
| 6 | Niveau 4 | 7,2 | 7,3 | 16,1 | 16,1 | 0,0 [-0,1 ; 0,0] |
| 6 | Tous | 6,7 | 6,7 | 15,2 | 15,4 | 0,0 [0,0 ; +0,1] |
| 10 | Niveau 5 | 3,0 | 2,9 | 5,8 | 5,6 | +0,1 [0,0 ; +0,1] |
| 10 | Niveau 4 | 3,2 | 3,2 | 6,3 | 6,4 | 0,0 [0,0 ; +0,1] |
| 10 | Tous | 3,1 | 3,1 | 6,1 | 6,1 | 0,0 [0,0 ; +0,1] |

Un gain négatif signifie une attente plus longue avec SmartEMS.
90e centile : 9 patients sur 10 attendent moins que cette durée.

## Solidité du résultat
Avec 3 ambulances et trois autres tirages au hasard, le gain des patients critiques reste entre 6,7 et 7,2 minutes.
Il dépend surtout du nombre d'appels : 0,3 minute avec 1 appel par heure. À 3 appels par heure, le système est saturé
(plus de 100 minutes d'attente avec la méthode simple) : le gain est très grand, mais les chiffres ne sont plus réalistes.

## Limites
- C'est une simulation, pas une mesure sur de vrais appels du SAMU.
- Hypothèses : 2 appels graves par heure, 15 minutes sur place, 20 minutes à l'hôpital, trafic de `traffic.py`,
  hôpitaux de `hospitals.py`, emplacements supposés pour les bases 4 à 10.
- Les ambulances repartent toujours de leur base.
- L'application applique la même règle que la simulation (liste d'attente par urgence, puis trajet réel le plus court),
  mais calcule le trafic à l'heure de l'alerte ; la simulation le calcule à l'heure du départ.

## Refaire le calcul
```
py benchmark.py
py benchmark_chart.py
```
