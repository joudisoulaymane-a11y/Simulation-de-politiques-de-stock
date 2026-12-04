"""Analyse des résultats du balayage (à lancer après run_experiments.py).

    python analyse.py

Étapes :
  1. choix des meilleurs paramètres de chaque politique pour chaque service cible (graine 42) ;
  2. RÉÉVALUATION de ces paramètres sur une demande neuve (graine 123) : c'est ce résultat
     qu'on annonce, car les paramètres ont été choisis sur la première demande ;
  3. comparaison appariée des politiques (même demande, intervalle de confiance sur la différence) ;
  4. courbe coût total en fonction du taux de service ;
  5. sensibilité de la politique (r, Q) à la variabilité de la demande, au délai et au coût de commande.

Fichiers produits : results/evaluation_hors_echantillon.csv, results/comparaison_appariee.csv,
results/courbe_cout_service.png, results/sensibilite.csv.
"""
import os
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from policies import Costs, generate_demand, simulate

# ----------------------------------------------------------------- paramètres de l'étude
DEMAND_MEAN = 20
L = 5
COSTS = Costs(K=100.0, h=0.5, p=5.0)
HORIZON, WARMUP = 365, 30
T = HORIZON + WARMUP
SERVICE_TARGETS = [0.90, 0.95, 0.98, 0.99]
SWEEP_CSV = "results/balayage.csv"
SEED_EVAL, N_EVAL = 123, 2000          # demande neuve pour la réévaluation
PARAM_COLS = {"rQ": ["r", "Q"], "sS": ["s", "S"], "RS": ["R", "S"]}
LABELS = {"rQ": "(r, Q)", "sS": "(s, S)", "RS": "(R, S)"}

df = pd.read_csv(SWEEP_CSV)


def best_for_target(policy, target):
    sub = df[(df["politique"] == policy) & (df["service_cycle"] >= target)]
    if sub.empty:
        return None
    row = sub.loc[sub["cout_moyen"].idxmin()]
    return tuple(int(row[c]) for c in PARAM_COLS[policy])


# ----------------------------------------------------------------- 1-3. réévaluation et comparaison appariée
demand_eval = generate_demand(N_EVAL, T, mean=DEMAND_MEAN, seed=SEED_EVAL)
eval_rows, paired_rows = [], []
print(f"Réévaluation sur une demande neuve (graine {SEED_EVAL}, {N_EVAL} réplications)\n")
for target in SERVICE_TARGETS:
    results = {}
    for policy in PARAM_COLS:
        params = best_for_target(policy, target)
        if params is None:
            continue
        res = simulate(policy, params, demand_eval, L=L, costs=COSTS, warmup=WARMUP)
        results[policy] = res
        eval_rows.append({
            "service_cible": target, "politique": policy,
            "parametres": ", ".join(f"{c}={v}" for c, v in zip(PARAM_COLS[policy], params)),
            "cout_moyen": res["cost_mean"], "ic95": res["cost_ci95"],
            "service_cycle": res["service_cycle"], "taux_remplissage": res["fill_rate"],
            "stock_moyen": res["avg_inventory"], "commandes_par_an": res["orders_per_rep"],
        })
    base = results["rQ"]["cost_per_rep"]
    for policy in ("sS", "RS"):
        if policy in results:
            diff = results[policy]["cost_per_rep"] - base
            paired_rows.append({
                "service_cible": target, "comparaison": f"{LABELS[policy]} - (r, Q)",
                "difference_moyenne": diff.mean(),
                "ic95": 1.96 * diff.std(ddof=1) / np.sqrt(len(diff)),
            })

ev = pd.DataFrame(eval_rows)
pa = pd.DataFrame(paired_rows)
os.makedirs("results", exist_ok=True)
ev.to_csv("results/evaluation_hors_echantillon.csv", index=False)
pa.to_csv("results/comparaison_appariee.csv", index=False)

print("Service cible | politique | paramètres   | coût moyen (IC 95 %)  | service obtenu | remplissage")
for _, r in ev.iterrows():
    print(f"{r['service_cible']:13.2f} | {LABELS[r['politique']]:9s} | {r['parametres']:12s} | "
          f"{r['cout_moyen']:8.0f} ± {r['ic95']:4.0f}      | {r['service_cycle']:14.3f} | {r['taux_remplissage']:.4f}")

print("\nComparaison appariée (différence de coût moyen, même demande)")
for _, r in pa.iterrows():
    sig = "significative" if abs(r["difference_moyenne"]) > r["ic95"] else "non significative"
    print(f"  service {r['service_cible']:.2f} : {r['comparaison']:18s} = {r['difference_moyenne']:+8.0f} "
          f"± {r['ic95']:.0f}  ({sig})")

# ----------------------------------------------------------------- 4. courbe coût - service
fig, ax = plt.subplots(figsize=(8, 5))
colors = {"rQ": "#1f77b4", "sS": "#2ca02c", "RS": "#d62728"}
thresholds = np.arange(0.80, 0.9951, 0.005)
for policy in PARAM_COLS:
    sub = df[df["politique"] == policy]
    xs, ys = [], []
    for thr in thresholds:
        ok = sub[sub["service_cycle"] >= thr]
        if not ok.empty:
            xs.append(thr)
            ys.append(ok["cout_moyen"].min())
    ax.plot(xs, ys, "-", color=colors[policy], label=f"{LABELS[policy]} (balayage)")
    pts = ev[ev["politique"] == policy]
    ax.plot(pts["service_cycle"], pts["cout_moyen"], "o", color=colors[policy], mfc="white",
            label=f"{LABELS[policy]} (demande neuve)")
ax.set_xlabel("Taux de service par cycle")
ax.set_ylabel("Coût total annuel moyen")
ax.set_title("Coût total en fonction du niveau de service")
ax.grid(alpha=0.3)
ax.legend()
fig.tight_layout()
fig.savefig("results/courbe_cout_service.png", dpi=150)
print("\nFigure enregistrée : results/courbe_cout_service.png")


# ----------------------------------------------------------------- 5. sensibilité de la politique (r, Q)
def negbin_demand(n_reps, n_days, mean, k, seed):
    """Demande binomiale négative : même moyenne que Poisson, variance mean + mean^2 / k."""
    rng = np.random.default_rng(seed)
    return rng.negative_binomial(k, k / (k + mean), size=(n_reps, n_days))


def best_rQ(demand, L_, costs, target=0.95):
    mu_L = DEMAND_MEAN * L_
    best = None
    for r in range(int(mu_L) - 10, int(mu_L) + 111, 3):
        for Q in range(40, 201, 10):
            res = simulate("rQ", (r, Q), demand, L=L_, costs=costs, warmup=WARMUP)
            if res["service_cycle"] >= target and (best is None or res["cost_mean"] < best[0]["cost_mean"]):
                best = (res, r, Q)
    return best


N_SENS = 600
SEED_SENS = 7
scenarios = [
    ("Base : Poisson, L = 5, K = 100", dict(L=5, K=100, kind="poisson")),
    ("Demande plus variable (variance 60)", dict(L=5, K=100, kind="negbin")),
    ("Délai L = 3", dict(L=3, K=100, kind="poisson")),
    ("Délai L = 8", dict(L=8, K=100, kind="poisson")),
    ("Coût de commande K = 50", dict(L=5, K=50, kind="poisson")),
    ("Coût de commande K = 200", dict(L=5, K=200, kind="poisson")),
]
sens_rows = []
print("\nSensibilité de (r, Q) à 95 % de service (600 réplications par scénario, graine 7)")
print("Scénario                              | (r, Q)     | coût moyen | service | stock de sécurité implicite | commandes/an")
t0 = time.time()
for name, sc in scenarios:
    if sc["kind"] == "poisson":
        dem = generate_demand(N_SENS, T, mean=DEMAND_MEAN, seed=SEED_SENS)
    else:
        dem = negbin_demand(N_SENS, T, DEMAND_MEAN, k=10, seed=SEED_SENS)
    out = best_rQ(dem, sc["L"], Costs(K=sc["K"], h=COSTS.h, p=COSTS.p))
    if out is None:
        print(f"{name:37s} | aucune combinaison de la grille n'atteint 95 %")
        continue
    res, r, Q = out
    ss = r - DEMAND_MEAN * sc["L"]
    sens_rows.append({"scenario": name, "r": r, "Q": Q, "cout_moyen": res["cost_mean"],
                      "service_cycle": res["service_cycle"], "stock_securite_implicite": ss,
                      "commandes_par_an": res["orders_per_rep"]})
    print(f"{name:37s} | ({r:3d}, {Q:3d}) | {res['cost_mean']:10.0f} | {res['service_cycle']:7.3f} | "
          f"{ss:27d} | {res['orders_per_rep']:.1f}")
pd.DataFrame(sens_rows).to_csv("results/sensibilite.csv", index=False)
print(f"\nSensibilité terminée en {time.time() - t0:.0f} s. Résultats : results/sensibilite.csv")
