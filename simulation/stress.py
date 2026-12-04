"""
stress.py: a line simulator that can break the model's assumptions on purpose.

Shares no code with model/. Used to verify the batch-arrival formula (C-017)
and to build the stress benchmark (companies whose true behavior violates the
model's assumptions: picking waves, rush hours, non-gamma work times, absent
workers).

Mechanics (exact for FIFO crews in series):
  * Arrival process, one of
      - "poisson": one order at a time at rate lam;
      - "batch":   batches at rate lam / E[X], each releasing X orders at the
                   same instant (all members arrive together);
      - "rush":    one at a time, rate alternating each hour between
                   lam*(1+amp) and lam*(1-amp) (same daily average).
  * Work times at station k: "gamma" (mean 1/mu, cv), or "lognormal"
    (same mean and cv, heavier right tail).
  * Absences: each simulated day of `day_hours`, each worker at a station is
    absent with probability p_absent; at least one worker always remains.
  * Orders reach station k when they leave station k-1; arrivals at k are
    re-sorted (crews can finish out of order) and served first come, first
    served by the earliest free present worker.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class StressStation:
    name: str
    service_rate: float      # orders/hour per worker
    workers: int
    cv: float = 1.0
    dist: str = "gamma"      # "gamma" | "lognormal"


def work_times(rng, mu: float, cv: float, n: int, dist: str = "gamma") -> np.ndarray:
    mean = 1.0 / mu
    if dist == "lognormal":
        s2 = np.log(1.0 + cv ** 2)
        return rng.lognormal(np.log(mean) - s2 / 2.0, np.sqrt(s2), n)
    if abs(cv - 1.0) < 1e-12:
        return rng.exponential(mean, n)
    k = 1.0 / cv ** 2
    return rng.gamma(k, mean / k, n)


def batch_sizes(rng, n_batches: int, kind: str, mean: float) -> np.ndarray:
    """Batch sizes >= 1 with the given mean. kind: 'fixed' | 'geometric' |
    'mixed' (half singles, half large waves)."""
    if kind == "fixed":
        return np.full(n_batches, int(round(mean)))
    if kind == "geometric":
        return rng.geometric(1.0 / mean, n_batches)
    if kind == "mixed":
        # singles with prob 1/2, else a wave of size W with 1/2 + W/2 = mean
        w = max(2, int(round(2 * mean - 1)))
        return np.where(rng.random(n_batches) < 0.5, 1, w)
    raise ValueError(kind)


def arrivals(rng, lam: float, n_orders: int, process: str = "poisson",
             batch_kind: str = "geometric", batch_mean: float = 1.0,
             rush_amp: float = 0.0) -> np.ndarray:
    if process == "poisson" or (process == "batch" and batch_mean <= 1.0 and batch_kind != "mixed"):
        return np.cumsum(rng.exponential(1.0 / lam, n_orders))
    if process == "batch":
        sizes = batch_sizes(rng, int(n_orders / batch_mean * 1.2) + 50, batch_kind, batch_mean)
        rate_b = lam / float(np.mean(sizes))
        t_b = np.cumsum(rng.exponential(1.0 / rate_b, sizes.size))
        out = np.repeat(t_b, sizes)
        while out.size < n_orders:  # top up (rare)
            more = batch_sizes(rng, 1000, batch_kind, batch_mean)
            tb = out[-1] + np.cumsum(rng.exponential(1.0 / rate_b, more.size))
            out = np.concatenate([out, np.repeat(tb, more)])
        return out[:n_orders]
    if process == "rush":
        # thinning of a Poisson process at the peak rate
        peak = lam * (1.0 + rush_amp)
        t, out = 0.0, []
        while len(out) < n_orders:
            gaps = rng.exponential(1.0 / peak, 4096)
            ts = t + np.cumsum(gaps)
            rate = np.where(np.floor(ts) % 2 == 0, lam * (1 + rush_amp), lam * (1 - rush_amp))
            keep = rng.random(ts.size) < rate / peak
            out.extend(ts[keep].tolist())
            t = ts[-1]
        return np.asarray(out[:n_orders])
    raise ValueError(process)


def stress_core(lam: float, stations: list[StressStation], n_orders: int, seed: int,
                process: str = "poisson", batch_kind: str = "geometric", batch_mean: float = 1.0,
                rush_amp: float = 0.0, p_absent: float = 0.0, day_hours: float = 8.0):
    """The simulation itself, in hours: one (arrive, begin, finish) triple of
    arrays per station, in order-id order."""
    rng = np.random.default_rng(seed)
    arrive = arrivals(rng, lam, n_orders, process, batch_kind, batch_mean, rush_amp)
    out = []
    for st in stations:
        order = np.argsort(arrive, kind="stable")
        work = work_times(rng, st.service_rate, st.cv, n_orders, st.dist)
        n_days = int(arrive.max() / day_hours) + 2
        if p_absent > 0:
            present = np.maximum(1, rng.binomial(st.workers, 1.0 - p_absent, n_days))
        else:
            present = np.full(n_days, st.workers)
        begin = np.empty(n_orders)
        finish = np.empty(n_orders)
        free = [(0.0, k) for k in range(st.workers)]
        heapq.heapify(free)
        for i in order:
            a = arrive[i]
            while True:
                t_free, k = heapq.heappop(free)
                s_ = a if a > t_free else t_free
                d = int(s_ // day_hours)
                if k < present[min(d, n_days - 1)]:
                    break
                heapq.heappush(free, ((d + 1) * day_hours, k))   # absent: back next day
            begin[i] = s_
            finish[i] = s_ + work[i]
            heapq.heappush(free, (finish[i], k))
        out.append((arrive, begin, finish))
        arrive = finish
    return out


def stress_line(lam: float, stations: list[StressStation], n_orders: int, seed: int,
                warmup_frac: float = 0.1, return_raw: bool = False, **kw):
    """Mean wait per station and mean time through the line (hours) after the
    warmup (orders taken in arrival order), plus first-station arrival times."""
    core = stress_core(lam, stations, n_orders, seed, **kw)
    first_arrive = core[0][0]
    w0 = int(n_orders * warmup_frac)
    idx = np.argsort(first_arrive, kind="stable")[w0:]
    waits = [b - a for a, b, _ in core]
    total = core[-1][2] - first_arrive
    if return_raw:
        return [w[idx] for w in waits], total[idx], first_arrive
    return [float(w[idx].mean()) for w in waits], float(total[idx].mean()), first_arrive


def stress_orders(lam: float, stations: list[StressStation], n_orders: int, seed: int,
                  start: str = "2026-09-01 06:00:00", **kw):
    """Order history in the standard table format (one row per order and
    station, millisecond timestamps), like eventlog.generate_orders."""
    import pandas as pd
    base = pd.Timestamp(start)
    to_ts = lambda h: base + pd.to_timedelta(np.round(h * 3.6e6), unit="ms")  # noqa: E731
    ids = np.char.add("SO-", np.char.zfill(np.arange(n_orders).astype(str), 6))
    core = stress_core(lam, stations, n_orders, seed, **kw)
    return pd.concat([pd.DataFrame({"order_id": ids, "station": st.name, "arrived_at": to_ts(a),
                                    "started_at": to_ts(b), "finished_at": to_ts(f)})
                      for st, (a, b, f) in zip(stations, core)], ignore_index=True)
