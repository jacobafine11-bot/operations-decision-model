"""
batch.py: waiting when orders are released in batches (picking waves).

C-017. The real footwear warehouse (results/real2.json) created 32,634 orders
in only 768 distinct minutes, up to 594 at once: orders arrive in batches,
not one at a time. The base model assumes one-at-a-time random arrivals.

Setup and notation
------------------
Batches arrive at random (Poisson) at rate lambda_B per hour. Each batch holds
X orders, X random with mean E[X] and second moment E[X^2]. The order rate is
lambda = lambda_B * E[X]. Work per order has mean E[S] = 1/mu and squared
coefficient of variation c_s^2.

The batch index
---------------
    I = E[X^2] / E[X]

I is the index of dispersion of the order counts: I = 1 when every batch is a
single order (plain Poisson arrivals), and I grows with batch size and with
how unequal the batches are. For fixed batches of size k, I = k.

Derivation, one worker (exact)
------------------------------
A tagged order waits for (a) the work already in the system when its batch
arrives, and (b) the orders ahead of it inside its own batch.

(a) Treat a whole batch as one super-job with work T = S_1 + ... + S_X. The
    batches form an M/G/1 queue, so by Pollaczek-Khinchine the wait of the
    batch's first order is lambda_B E[T^2] / (2(1 - rho)), with
        E[T^2] = E[X] Var(S) + E[X^2] E[S]^2.
(b) A randomly chosen order is in a batch of size k with probability
    proportional to k (size-biased), and is equally likely to be in any of
    its k positions, so the expected number ahead of it in its batch is
        sum_k k p_k (k - 1)/2 / E[X] = (E[X^2] - E[X]) / (2 E[X]) = (I - 1)/2.
    Each takes E[S].

Adding, and writing lambda = lambda_B E[X], rho = lambda E[S]:

    Wq = E[S] / (1 - rho) * [ rho (1 + c_s^2) / 2 + (I - 1) / 2 ]          (B1)

With I = 1 this is Pollaczek-Khinchine; with c_s = 1 and I = 1 it is M/M/1.

Equivalent arrival variability, and crews (approximation)
----------------------------------------------------------
The model's wait formula (E2) is
    Wq = C(c,a) / (c mu - lambda) * (c_a^2 + c_s^2) / 2.
For one worker C = rho, so E2 reproduces (B1) exactly when

    c_a^2 = 1 + (I - 1) / rho.                                              (B2)

For crews (c > 1) the model uses (B2) inside E2. That is an approximation;
it is labeled so, and it is held to a tolerance against simulation, never
claimed equivalent. A second, common approximation (QNA-style, c_a^2 = I) is
kept for comparison: at c = 1 it misses the within-batch term by a factor rho.
"""
from __future__ import annotations

import numpy as np

from guardrails import ModelError


def batch_index(sizes) -> float:
    """I = E[X^2] / E[X] from observed batch sizes (orders per batch)."""
    x = np.asarray(sizes, dtype=float)
    x = x[x > 0]
    if x.size == 0:
        raise ModelError("no batches")
    return float(np.mean(x ** 2) / np.mean(x))


def batches_from_timestamps(times, window: float = 0.0):
    """Group order timestamps into batches: orders whose timestamps are within
    `window` of the previous order in the batch share a batch. window = 0
    groups identical timestamps only. Returns batch sizes in time order."""
    t = np.sort(np.asarray(times, dtype=float))
    if t.size == 0:
        return np.array([], dtype=int)
    breaks = np.flatnonzero(np.diff(t) > window) + 1
    edges = np.concatenate(([0], breaks, [t.size]))
    return np.diff(edges)


def batch_arrival_scv(index: float, rho: float) -> float:
    """(B2): the arrival SCV that makes E2 exact for one worker under batch
    arrivals with batch index I. Requires 0 < rho < 1."""
    if not 0.0 < rho < 1.0:
        raise ModelError("rho must be in (0, 1)")
    return 1.0 + (index - 1.0) / rho


def mxg1_wq(order_rate: float, service_rate: float, service_cv: float,
            index: float) -> float:
    """(B1): exact mean wait in line, hours, for one worker with batch
    Poisson arrivals (orders/hr), batch index I, and general work times."""
    es = 1.0 / service_rate
    rho = order_rate * es
    if not rho < 1.0:
        raise ModelError(f"utilization {rho:.3f} is not below 1")
    return es / (1.0 - rho) * (rho * (1.0 + service_cv ** 2) / 2.0 + (index - 1.0) / 2.0)


def crew_batch_wq(order_rate: float, service_rate: float, servers: int,
                  service_cv: float, index: float, erlang_c_value: float) -> tuple[float, float, float]:
    """Crew wait under batch arrivals (C-017). Returns (point, low_mech, high_mech), hours.

    Two mechanisms bound the within-batch delay:
      * 'b2' (exact at one worker): c_a^2 = 1 + (I - 1)/rho. For crews it is too
        low when the crew is large, because it scales the within-batch delay by
        C/rho < 1.
      * 'b3' (every batch meets a fully busy crew): the orders ahead of you in
        your batch are served at the crew's combined speed c*mu, so the extra
        wait is (I - 1) / (2 c mu (1 - rho)), i.e. c_a^2 = 1 + (I - 1)/C. Too
        high when workers are often idle.
    The point estimate is their geometric mean, chosen on the development grid
    (results/c017_dev.json: median error 3.7%, 90th percentile 9.9%) and
    confirmed on a pre-registered held-out grid (docs/PREREGISTRATION_C017.md).
    At one worker C = rho, so all three coincide with the exact formula (B1).
    """
    c, mu, lam = servers, service_rate, order_rate
    rho = lam / (c * mu)
    if not 0.0 < rho < 1.0:
        raise ModelError(f"utilization {rho:.3f} is not in (0, 1)")
    base = erlang_c_value / (c * mu - lam)
    w_b2 = base * ((1.0 + (index - 1.0) / rho) + service_cv ** 2) / 2.0
    w_b3 = base * ((1.0 + (index - 1.0) / erlang_c_value) + service_cv ** 2) / 2.0
    return float(np.sqrt(w_b2 * w_b3)), float(min(w_b2, w_b3)), float(max(w_b2, w_b3))


def after_wave_wq(order_rate: float, service_rate: float, servers: int, service_cv: float,
                  index: float, erlang_c_value: float, linked_scv: float, rho_wave: float) -> float:
    """C-019: wait at the station right after a wave station, hours.

    Two mechanisms bound what that station sees:
      * smoothed: the linking equation applied to the wave stream's long-run
        dispersion I (a stable station passes on as many orders as it
        receives, so the long-run count variance is preserved). linked_scv is
        that result. Right when the wave station is busy.
      * intact: the waves reach this station as they left the floor (C-017
        crew formula with the same I). Right when the wave station is idle.
    Blend in log space with the linking equation's own weights:
        Wq = W_smoothed^(rho_w^2) * W_intact^(1 - rho_w^2).
    No fitted constant. Chosen on results/c019_dev.json; held-out test in
    docs/PREREGISTRATION_C019.md.
    """
    c, mu, lam = servers, service_rate, order_rate
    base = erlang_c_value / (c * mu - lam)
    w_smooth = base * (linked_scv + service_cv ** 2) / 2.0
    w_intact = crew_batch_wq(lam, mu, c, service_cv, index, erlang_c_value)[0]
    w = rho_wave ** 2
    return float(w_smooth ** w * w_intact ** (1.0 - w))


def effective_arrival_scv(wq: float, order_rate: float, service_rate: float, servers: int,
                          service_cv: float, erlang_c_value: float) -> float:
    """The arrival SCV that makes E2 return a given wait; used to carry a batch
    station's variability down the line with the QNA linking equation."""
    base = erlang_c_value / (servers * service_rate - order_rate)
    return max(2.0 * wq / base - service_cv ** 2, 1e-12)
