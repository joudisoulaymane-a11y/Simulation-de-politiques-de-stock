"""Balayage des paramètres des politiques (r, Q), (s, S) et (R, S).

    python run_experiments.py

Le script simule chaque combinaison de paramètres sur LA MÊME matrice de demande
(nombres aléatoires communs), puis enregistre tous les résultats dans
results/balayage.csv. Il affiche ensuite, pour chaque politique, la combinaison de
coût minimal qui atteint chaque niveau de service cible.

ATTENTION : les paramètres "optimaux" choisis ici le sont sur la demande de la graine
SEED. Pour annoncer un résultat, réévaluez-les ensuite sur une demande neuve (autre graine).
"""
import os
import time

import numpy as np
import pandas as pd

from policies import Costs, generate_demand, simulate

# ----------------------------------------------------------------- paramètres de l'étude
DEMAND_MEAN = 20          # demande journalière moyenne (loi de Poisson)
L = 5                     # délai de livraison (jours)
COSTS = Costs(K=100.0, h=0.5, p=5.0)
N_REPS = 1000             # nombre de réplications
HORIZON, WARMUP = 365, 30
SEED = 42
SERVICE_TARGETS = [0.90, 0.95, 0.98, 0.99]
OUTPUT = "results/balayage.csv"

T = HORIZON + WARMUP
demand = generate_demand(N_REPS, T, mean=DEMAND_MEAN, seed=SEED)


# ----------------------------------------------------------------- grilles de paramètres
def grid_rQ():
    for r in range(90, 171, 2):
        for Q in range(40, 201, 10):
            yield "rQ", (r, Q), dict(r=r, Q=Q)


def grid_sS():
    for s in range(90, 171, 2):
        for gap in range(20, 201, 10):               # écart S - s
            yield "sS", (s, s + gap), dict(s=s, S=s + gap)


def grid_RS():
    for R in range(1, 11):
        base = DEMAND_MEAN * (L + R)                 # demande moyenne pendant R + L jours
        for S in range(base, base + 101, 2):
            yield "RS", (R, S), dict(R=R, S=S)


# ----------------------------------------------------------------- balayage
rows = []
t_start = time.time()
for name, grid in [("(r, Q)", grid_rQ), ("(s, S)", grid_sS), ("(R, S)", grid_RS)]:
    t0 = time.time()
    count = 0
    for policy, params, labels in grid():
        res = simulate(policy, params, demand, L=L, costs=COSTS, warmup=WARMUP)
        rows.append({
            "politique": policy,
            "r": labels.get("r", np.nan), "Q": labels.get("Q", np.nan),
            "s": labels.get("s", np.nan), "S": labels.get("S", np.nan),
            "R": labels.get("R", np.nan),
            "cout_moyen": res["cost_mean"],
            "ic95": res["cost_ci95"],
            "cout_commande": res["order_cost"],
            "cout_possession": res["hold_cost"],
            "cout_rupture": res["short_cost"],
            "service_cycle": res["service_cycle"],
            "taux_remplissage": res["fill_rate"],
            "stock_moyen": res["avg_inventory"],
            "commandes_par_an": res["orders_per_rep"],
        })
        count += 1
    print(f"{name} : {count} combinaisons simulées en {time.time() - t0:.1f} s")

df = pd.DataFrame(rows)
df["graine"] = SEED
df["n_replications"] = N_REPS

os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
df.to_csv(OUTPUT, index=False)
print(f"\n{len(df)} lignes enregistrées dans {OUTPUT} (durée totale : {time.time() - t_start:.0f} s)")

# ----------------------------------------------------------------- aperçu : meilleur coût par service cible
PARAM_COLS = {"rQ": ["r", "Q"], "sS": ["s", "S"], "RS": ["R", "S"]}
print("\nMeilleure combinaison (coût moyen annuel minimal) par niveau de service cible")
print("politique | service cible | paramètres | coût moyen | service obtenu | taux de remplissage")
for policy, cols in PARAM_COLS.items():
    sub = df[df["politique"] == policy]
    for target in SERVICE_TARGETS:
        ok = sub[sub["service_cycle"] >= target]
        if ok.empty:
            print(f"{policy:>9} | {target:13.2f} | aucune combinaison de la grille n'atteint ce service")
            continue
        best = ok.loc[ok["cout_moyen"].idxmin()]
        par = ", ".join(f"{c}={int(best[c])}" for c in cols)
        print(f"{policy:>9} | {target:13.2f} | {par:10s} | {best['cout_moyen']:10.0f} | "
              f"{best['service_cycle']:14.3f} | {best['taux_remplissage']:.4f}")

print("\nRappel : ces paramètres sont choisis sur la graine", SEED,
      "- réévaluez-les sur une demande neuve avant de conclure.")
