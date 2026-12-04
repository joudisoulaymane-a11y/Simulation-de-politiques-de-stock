"""Simulation de politiques de stock : (r, Q), (s, S) et (R, S), avec ventes perdues.

Ordre des événements d'une journée t :
  1. réception des commandes qui arrivent au début du jour t ;
  2. demande du jour t, servie avec le stock disponible (le reste est perdu) ;
  3. coûts de possession (stock de fin de journée) et de rupture ;
  4. revue du stock et décision de commande, en fin de journée.

Une commande passée en fin de jour t arrive au début du jour t + L + 1 :
elle est donc exposée à la demande des L jours t+1, ..., t+L.

Position de stock : IP = stock physique + commandes en cours
(en ventes perdues, il n'y a pas de ruptures différées).

Toutes les réplications sont simulées en parallèle avec NumPy : seule la boucle
sur les jours est écrite en Python.
"""
from dataclasses import dataclass

import numpy as np


@dataclass
class Costs:
    K: float = 100.0   # coût fixe par commande
    h: float = 0.5     # coût de possession par unité et par jour (stock de fin de journée)
    p: float = 5.0     # coût de rupture par unité perdue


def generate_demand(n_reps, n_days, mean=20.0, seed=42):
    """Demande journalière de Poisson, une ligne par réplication.

    Utilisez la MÊME matrice pour comparer plusieurs politiques (nombres aléatoires
    communs) : les comparaisons sont beaucoup plus précises.
    """
    rng = np.random.default_rng(seed)
    return rng.poisson(mean, size=(n_reps, n_days))


def simulate(policy, params, demand, L=5, costs=Costs(), warmup=30):
    """Simule une politique sur toutes les réplications de `demand`.

    policy : "rQ" (params = (r, Q)), "sS" (params = (s, S)) ou "RS" (params = (R, S)).
    demand : tableau (réplications, jours) ; les `warmup` premiers jours ne comptent pas.

    Les coûts renvoyés sont des totaux sur (jours - warmup) jours, par réplication.
    """
    reps, T = demand.shape
    if policy == "rQ":
        r, Q = params
        start = r + Q
    elif policy == "sS":
        s, S = params
        start = S
    elif policy == "RS":
        R, S = params
        start = S
    else:
        raise ValueError("policy doit valoir 'rQ', 'sS' ou 'RS'")

    on_hand = np.full(reps, float(start))
    on_order = np.zeros(reps)
    pipeline = np.zeros((reps, T + L + 2))          # pipeline[:, j] = quantités reçues au jour j
    order_placed = np.zeros((reps, T), dtype=bool)
    stockout = np.zeros((reps, T), dtype=bool)
    ip_at_order = np.full((reps, T), np.nan)       # position de stock juste avant chaque commande
    hold = np.zeros(reps)
    short = np.zeros(reps)
    n_orders = np.zeros(reps)
    tot_demand = np.zeros(reps)
    tot_lost = np.zeros(reps)
    inv_sum = np.zeros(reps)

    for t in range(T):
        # 1. réceptions
        arrived = pipeline[:, t]
        on_hand += arrived
        on_order -= arrived
        # 2. demande
        d = demand[:, t]
        sold = np.minimum(on_hand, d)
        lost = d - sold
        on_hand -= sold
        # 3. coûts (après la période de chauffe)
        measuring = t >= warmup
        if measuring:
            hold += costs.h * on_hand
            short += costs.p * lost
            tot_demand += d
            tot_lost += lost
            inv_sum += on_hand
            stockout[:, t] = lost > 0
        # 4. revue et commande
        ip = on_hand + on_order
        if policy == "rQ":
            k = np.where(ip <= r, np.ceil((r + 1 - ip) / Q), 0.0)   # plusieurs lots si besoin
            q = k * Q
        elif policy == "sS":
            q = np.where(ip <= s, S - ip, 0.0)
        else:
            q = np.maximum(S - ip, 0.0) if t % R == 0 else np.zeros(reps)
        placed = q > 0
        pipeline[placed, t + L + 1] += q[placed]
        on_order += q
        if measuring:
            order_placed[:, t] = placed
            ip_at_order[placed, t] = ip[placed]
            n_orders += placed

    order_cost = costs.K * n_orders
    cost = order_cost + hold + short

    # Taux de service par cycle. Le stock ne peut s'épuiser que juste avant l'arrivée d'une
    # commande : un cycle (entre deux réceptions) a donc une rupture si et seulement si il y a
    # des ventes perdues le jour t + L, dernier jour avant l'arrivée de la commande passée en t.
    # On compte donc, pour chaque commande passée en t, "pas de vente perdue au jour t + L".
    # (Regarder tous les jours t+1 ... t+L compterait plusieurs fois une même rupture, car
    # plusieurs commandes sont souvent en cours en même temps.)
    ts = np.arange(warmup, T - L)                 # commandes dont le jour d'arrivée est observé
    mask = order_placed[:, ts]
    cycle_ok = ~stockout[:, ts + L][mask]         # une valeur par commande
    ip_before = ip_at_order[:, ts][mask]          # position de stock avant cette commande
    service_cycle = float(cycle_ok.mean()) if cycle_ok.size else float("nan")

    n = len(cost)
    return {
        "cost_per_rep": cost,
        "cost_mean": float(cost.mean()),
        "cost_ci95": float(1.96 * cost.std(ddof=1) / np.sqrt(n)) if n > 1 else float("nan"),
        "order_cost": float(order_cost.mean()),
        "hold_cost": float(hold.mean()),
        "short_cost": float(short.mean()),
        "service_cycle": service_cycle,
        "cycle_ok": cycle_ok,
        "ip_before_order": ip_before,
        "fill_rate": float(1.0 - tot_lost.sum() / tot_demand.sum()),
        "avg_inventory": float(inv_sum.sum() / (reps * (T - warmup))),
        "orders_per_rep": float(n_orders.mean()),
    }
