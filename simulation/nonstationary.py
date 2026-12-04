"""nonstationary.py: independent simulator for a FCFS crew whose arrival rate changes hour by hour.
Shares no code with model/. Piecewise-constant Poisson arrivals (exact: Poisson count per hour,
uniform times within the hour), gamma service times, c identical servers, first come first served
(each order goes to the server that frees up first, which is exact for FCFS with identical servers)."""
from __future__ import annotations

import heapq

import numpy as np


def simulate(hour_starts: np.ndarray, rates: np.ndarray, servers: int, mean_service_h: float,
             service_cv: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """hour_starts: start time (hours) of each one-hour slot; rates: orders/hour in that slot.
    Returns (arrival times, waits in line), both in hours, in arrival order."""
    rng = np.random.default_rng(seed)
    n = rng.poisson(rates)
    arr = np.repeat(hour_starts, n) + rng.random(n.sum())
    arr.sort()
    k = 1.0 / service_cv ** 2
    svc = rng.gamma(k, mean_service_h / k, arr.size)
    free = [0.0] * servers
    heapq.heapify(free)
    wait = np.empty(arr.size)
    for i, (a, s) in enumerate(zip(arr, svc)):
        f = heapq.heappop(free)
        start = a if a > f else f
        wait[i] = start - a
        heapq.heappush(free, start + s)
    return arr, wait
