"""renewal.py: independent GI/G/c simulator for check B4 of C-023 (filed as C-021). Shares no code with model/.
Gamma interarrival times with a chosen SCV, gamma service times, c identical servers, first come first served
(each order goes to the server that frees up first). Mean wait in line with a batch-means 95% interval."""
from __future__ import annotations

import heapq

import numpy as np


def simulate_wq(arrival_rate: float, arrival_scv: float, service_rate: float, service_cv: float,
                servers: int, n: int = 400_000, warmup: int = 40_000, batches: int = 20, seed: int = 0):
    rng = np.random.default_rng(seed)
    ka = 1.0 / arrival_scv
    gaps = rng.gamma(ka, 1.0 / (ka * arrival_rate), n)
    arr = np.cumsum(gaps)
    ks = 1.0 / service_cv ** 2
    svc = rng.gamma(ks, 1.0 / (ks * service_rate), n)
    free = [0.0] * servers
    heapq.heapify(free)
    wait = np.empty(n)
    for i in range(n):
        f = heapq.heappop(free)
        a = arr[i]
        s = a if a > f else f
        wait[i] = s - a
        heapq.heappush(free, s + svc[i])
    w = wait[warmup:]
    bm = w[: len(w) // batches * batches].reshape(batches, -1).mean(1)
    mean = float(bm.mean())
    half = 2.093 * float(bm.std(ddof=1)) / np.sqrt(batches)   # t(19) 97.5%
    return mean, half
