# Simulation de politiques de stock : (r, Q), (s, S) et (R, S)

Simulateur Monte Carlo qui compare trois politiques de réapprovisionnement d'un article sous demande aléatoire, et mesure le compromis entre **coût total** et **niveau de service**. Les résultats sont validés par des calculs à la main, par la quantité économique et par la théorie des stocks, puis réévalués sur une demande neuve.

## Résultats en bref

| Résultat (demande neuve, 2 000 réplications) | Valeur |
|---|---|
| Coût annuel de (r, Q) pour 95 % de service | 18 383 (r = 130, Q = 90) |
| Surcoût pour passer de 95 % à 99 % de service | +7,3 % (19 733) |
| Surcoût de (R, S) par rapport à (r, Q) à 95 % | +2,3 % (+427, IC 95 % ± 10) |
| Écart entre (s, S) et (r, Q) | moins de 0,1 % : politiques équivalentes |
| Stock de sécurité implicite pour 95 % de service | 30 unités, contre 16 prévues par la théorie en révision continue |


## Problème et hypothèses

Un article, un entrepôt, un fournisseur. Les paramètres de l'étude :

| Paramètre | Valeur |
|---|---|
| Demande journalière | Poisson de moyenne 20 |
| Délai de livraison L | 5 jours (constant) |
| Coût de commande K | 100 par commande |
| Coût de possession h | 0,5 par unité et par jour (stock de fin de journée) |
| Coût de rupture p | 5 par unité perdue |
| Horizon | 365 jours, après 30 jours de chauffe |
| Ruptures | **ventes perdues** (pas de ruptures différées) |

**Ordre des événements d'une journée :** réception des commandes qui arrivent, demande servie avec le stock disponible, calcul des coûts, puis revue du stock et décision de commande en fin de journée. Une commande passée en fin de jour t arrive au début du jour t + L + 1.

## Les trois politiques

La **position de stock** IP est le stock physique plus les commandes en cours. C'est elle, et non le stock physique, qui déclenche les commandes.

| Politique | Règle | Paramètres |
|---|---|---|
| (r, Q) | Si IP ≤ r, commander Q (plusieurs lots si l'IP est très basse) | r, Q |
| (s, S) | Si IP ≤ s, commander S − IP | s, S |
| (R, S) | Tous les R jours, commander S − IP | R, S |

## Méthode

1. **Simulateur** (`policies.py`) : toutes les réplications sont simulées en parallèle avec NumPy, seule la boucle sur les jours est écrite en Python.
2. **Nombres aléatoires communs :** toutes les politiques sont comparées sur la même matrice de demande, ce qui rend les comparaisons beaucoup plus précises.
3. **Balayage** (`run_experiments.py`) : 1 986 combinaisons de paramètres simulées sur 1 000 réplications (697 pour (r, Q), 779 pour (s, S), 510 pour (R, S)), résultats dans `results/balayage.csv`.
4. **Sélection :** pour chaque service cible (90, 95, 98 et 99 %), la combinaison de coût moyen minimal parmi celles qui atteignent le service.
5. **Réévaluation** (`analyse.py`) : les paramètres retenus sont réévalués sur une **demande neuve** (autre graine, 2 000 réplications), car ils ont été choisis sur la première demande.
6. **Comparaison appariée :** différence de coût entre politiques sur la même demande, avec intervalle de confiance à 95 %.

**Indicateurs :** coût total (commande + possession + rupture), taux de service par cycle (part des cycles de réapprovisionnement sans aucune vente perdue), taux de remplissage (part de la demande servie depuis le stock), stock moyen, nombre de commandes.

## Validation du simulateur

`validation.py` vérifie le simulateur avant tout balayage :

| Test | Résultat attendu et obtenu |
|---|---|
| Demande constante de 20, r = 100, Q = 100 (calcul à la main) | Coût annuel de 14 600, aucune rupture |
| Demande constante de 20, r = 80, Q = 100 | Service par cycle = 0, taux de remplissage = 100 / 120 = 0,833 |
| Poisson, Q = 200 (une seule commande en cours à la fois) | Service simulé égal à la théorie P(D<sub>L</sub> ≤ IP), à moins de 0,01 |
| Coût selon Q avec un stock de sécurité fixe | Minimum à Q = 90, pour Q\* = √(2·K·d / h) = 89,4 |

## Résultats

Résultats sur une demande neuve (graine 123, 2 000 réplications). Les coûts sont des moyennes annuelles avec leur intervalle de confiance à 95 %.

| Service cible | (r, Q) | (s, S) | (R, S) |
|---|---|---|---|
| 90 % | 17 806 ± 8<br>r = 126, Q = 90<br>service 0,923 | 17 789 ± 7<br>s = 126, S = 206<br>service 0,921 | 18 002 ± 11<br>R = 4, S = 196<br>service 0,913 |
| 95 % | 18 383 ± 8<br>r = 130, Q = 90<br>service 0,957 | 18 371 ± 8<br>s = 130, S = 210<br>service 0,957 | 18 810 ± 13<br>R = 5, S = 222<br>service 0,950 |
| 98 % | 19 382 ± 9<br>r = 136, Q = 90<br>service 0,985 | 19 366 ± 8<br>s = 136, S = 216<br>service 0,985 | 19 786 ± 13<br>R = 4, S = 208<br>service 0,984 |
| 99 % | 19 733 ± 9<br>r = 138, Q = 90<br>service 0,990 | 19 715 ± 8<br>s = 138, S = 218<br>service 0,990 | 20 476 ± 13<br>R = 4, S = 212<br>service 0,992 |

**Ce qu'il faut retenir**

- **Le service coûte de plus en plus cher.** Pour (r, Q), passer de 90 à 95 % coûte +3,2 %, et de 95 à 99 % coûte +7,3 %. Le surcoût vient presque entièrement du stock de sécurité supplémentaire (coût de possession de 10 201 à 11 605, coût de rupture de 97 à 20).
- **(r, Q) et (s, S) sont équivalentes.** L'écart apparié est de −12 à −18 par an, soit moins de 0,1 %, pour les mêmes services.
- **(R, S) est la plus chère**, de +196 (+1,1 %) à 90 % de service jusqu'à +743 (+3,8 %) à 99 %, parce qu'une revue périodique doit couvrir R + L jours. Elle a en revanche moins de commandes (73 par an contre 81).
- **La théorie sous-estime le stock de sécurité nécessaire.** En révision continue, un service de 95 % demanderait r ≈ 116 (moyenne 100 + 1,645 × écart-type 10). Avec une revue quotidienne, il faut r = 130 : la position de stock passe sous r d'environ 10 unités à la fois, car la demande journalière est du même ordre que le stock de sécurité.
- **Q\* est confirmée :** le Q optimal de la grille (pas de 10) est 90 pour tous les niveaux de service, pour 89,4 en théorie.

## Sensibilité de (r, Q) à 95 % de service

600 réplications par scénario ; les coûts sont à comparer à celui du scénario de base (18 237 sur ces mêmes réplications).

| Scénario | (r, Q) optimal | Coût | Écart avec la base |
|---|---|---|---|
| Base : Poisson, L = 5, K = 100 | (129, 90) | 18 237 | - |
| Demande plus variable (variance 60 au lieu de 20) | (144, 90) | 21 020 | +15,3 % |
| Délai L = 3 | (89, 90) | 18 041 | −1,1 % |
| Délai L = 8 | (192, 90) | 18 891 | +3,6 % |
| Coût de commande K = 50 | (129, 70) | 13 566 | −25,6 % |
| Coût de commande K = 200 | (132, 130) | 25 482 | +39,7 % |

Une demande plus variable coûte +15,3 % parce qu'elle exige plus de stock de sécurité (le stock de sécurité implicite passe de 29 à 44 unités). Le coût de commande K a l'effet le plus fort sur le coût total, mais pas sur le stock de sécurité (29 à 32 unités) : il change surtout Q, qui suit la formule de la quantité économique (70 pour K = 50 et 130 pour K = 200, contre 63 et 126 en théorie).

## Exécution

```bash
pip install -r requirements.txt
python validation.py          # tests du simulateur (quelques secondes)
python run_experiments.py     # balayage des paramètres (environ 1 minute)
python analyse.py             # réévaluation, comparaison, figure, sensibilité (environ 2 minutes)
```

Les résultats sont enregistrés dans `results/`. Les graines sont fixées (42 pour le balayage, 123 pour la réévaluation, 7 pour la sensibilité) : les résultats sont reproductibles.

## Limites

- **Ventes perdues** : avec des ruptures différées, les coûts et les services seraient différents.
- **Un seul article**, un délai constant et une demande stationnaire. La saisonnalité, les délais aléatoires et plusieurs articles sont des extensions.
- **Les paramètres optimaux sont cherchés sur une grille** (pas de 2 pour r, de 10 pour Q), donc le coût minimal est approché à ce pas près.
- **Les intervalles de confiance ne mesurent que le bruit de simulation**, pas l'incertitude sur les paramètres du problème (coûts, loi de la demande).
- **Le service par cycle** est mesuré par l'absence de ventes perdues le dernier jour avant chaque arrivée, ce qui équivaut à l'absence de rupture pendant le cycle. Il diffère du taux de remplissage, qui est en général nettement plus élevé.

## Contenu du dépôt

- `policies.py` : simulateur des trois politiques
- `validation.py` : tests de validation
- `run_experiments.py` : balayage des paramètres
- `analyse.py` : réévaluation, comparaison appariée, courbe coût-service et sensibilité
- `requirements.txt` : dépendances (numpy, scipy, pandas, matplotlib)
- `results/` : tableaux CSV et figure générés par les scripts

## Auteur

Soulaymane JOUDI - Élève-ingénieur INSEA, Sciences de la Décision et Recherche Opérationnelle

Contact : joudisoulaymane@gmail.com
