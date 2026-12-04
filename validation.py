"""Tests de validation du simulateur : à exécuter AVANT tout balayage de paramètres.

    python validation.py
"""
import numpy as np
from scipy.stats import poisson

from policies import Costs, generate_demand, simulate

HORIZON, WARMUP, L = 365, 30, 5
T = HORIZON + WARMUP
costs = Costs(K=100.0, h=0.5, p=5.0)
DEMAND_MEAN = 20

# ---------------------------------------------------------------------------
# Test 1 : demande constante de 20 par jour, sans rupture, calcul à la main.
# Avec r = L x d = 100 et Q = 100 (5 jours de demande), chaque commande arrive
# exactement quand le stock s'épuise.
#   commandes : 365 / 5 = 73 commandes, soit 73 x 100 = 7 300
#   stock de fin de journée sur un cycle de 5 jours : 80, 60, 40, 20, 0
#   -> moyenne 40 unités, possession = 0,5 x 40 x 365 = 7 300
#   coût total attendu : 14 600, aucune vente perdue
# ---------------------------------------------------------------------------
res = simulate("rQ", (100, 100), np.full((1, T), DEMAND_MEAN), L=L, costs=costs, warmup=WARMUP)
print("Test 1 - déterministe sans rupture (r=100, Q=100)")
print(f"  coût total : {res['cost_mean']:.0f}   (attendu : 14600)")
print(f"  ruptures   : {res['short_cost']:.0f}       (attendu : 0)")
assert abs(res["cost_mean"] - 14600) < 1e-6 and res["short_cost"] == 0

# ---------------------------------------------------------------------------
# Test 2 : demande constante de 20 par jour, AVEC rupture à chaque cycle.
# Avec r = 80, la commande est passée quand il reste 80 unités, et arrive 6 jours
# plus tard : le cycle dure 6 jours, 120 unités sont demandées, 100 sont servies,
# 20 sont perdues le dernier jour. Donc :
#   taux de service par cycle = 0 (chaque cycle a une rupture)
#   taux de remplissage = 100 / 120 = 0.833
# ---------------------------------------------------------------------------
res = simulate("rQ", (80, 100), np.full((1, T), DEMAND_MEAN), L=L, costs=costs, warmup=WARMUP)
print("\nTest 2 - déterministe avec rupture (r=80, Q=100)")
print(f"  service par cycle    : {res['service_cycle']:.3f}   (attendu : 0.000)")
print(f"  taux de remplissage  : {res['fill_rate']:.3f}   (attendu : 0.833)")
assert res["service_cycle"] == 0 and abs(res["fill_rate"] - 100 / 120) < 0.005

# ---------------------------------------------------------------------------
# Test 3 : demande de Poisson(20). La demande pendant le délai suit une loi de
# Poisson(100). Si la position de stock juste avant une commande vaut IP, la
# probabilité de ne pas avoir de rupture avant l'arrivée est P(D_L <= IP).
# Attention : avec une revue quotidienne, IP est en moyenne NETTEMENT SOUS r
# (la position franchit r d'un seul coup, d'environ 10 unités ici). Le service
# n'est donc pas P(D_L <= r). Le service simulé doit être proche de
# la moyenne des P(D_L <= IP), et un peu au-dessus à service faible car les ventes
# perdues ne s'accumulent pas.
# ---------------------------------------------------------------------------
demand = generate_demand(2000, T, mean=DEMAND_MEAN, seed=42)
print("\nTest 3 - Poisson(20), (r, Q=89), 2000 réplications")
print("     r | IP moyen avant commande | service simulé | moyenne P(D_L<=IP) | P(D_L<=r)")
for r in (116, 126, 136):
    res = simulate("rQ", (r, 89), demand, L=L, costs=costs, warmup=WARMUP)
    th_ip = poisson.cdf(res["ip_before_order"], DEMAND_MEAN * L).mean()
    print(f"   {r:3d} | {res['ip_before_order'].mean():23.1f} | {res['service_cycle']:14.3f} | "
          f"{th_ip:18.3f} | {poisson.cdf(r, DEMAND_MEAN * L):9.3f}")
    assert 0 <= res["service_cycle"] - th_ip < 0.08

# ---------------------------------------------------------------------------
# Test 3b : quand Q est grand (Q = 200 > L x d = 100), il n'y a jamais plus d'une commande
# en cours : le service simulé doit alors coïncider avec la théorie (écart < 0,01).
# Ce test valide le chronométrage du simulateur (jour d'arrivée, calcul de l'IP).
# ---------------------------------------------------------------------------
print("\nTest 3b - une seule commande en cours à la fois (Q = 200)")
for r in (116, 126, 136):
    res = simulate("rQ", (r, 200), demand, L=L, costs=costs, warmup=WARMUP)
    th_ip = poisson.cdf(res["ip_before_order"], DEMAND_MEAN * L).mean()
    print(f"  r = {r}   service simulé = {res['service_cycle']:.3f}   théorie = {th_ip:.3f}")
    assert abs(res["service_cycle"] - th_ip) < 0.01

# ---------------------------------------------------------------------------
# Test 4 : quantité économique. Avec un stock de sécurité fixe et confortable,
# le coût total en fonction de Q doit être minimal près de
# Q* = sqrt(2 K d / h) = sqrt(2 x 100 x 20 / 0,5) = 89.4.
# ---------------------------------------------------------------------------
print("\nTest 4 - coût total selon Q (r = 130, 2000 réplications)")
best = None
for Q in range(50, 141, 10):
    c = simulate("rQ", (130, Q), demand, L=L, costs=costs, warmup=WARMUP)["cost_mean"]
    best = (c, Q) if best is None or c < best[0] else best
    print(f"  Q = {Q:3d}   coût = {c:9.1f}")
print(f"  minimum sur la grille : Q = {best[1]}   (théorie : Q* = {np.sqrt(2*100*20/0.5):.1f})")
assert abs(best[1] - 89.4) <= 10

print("\nTous les tests de validation sont passés.")
