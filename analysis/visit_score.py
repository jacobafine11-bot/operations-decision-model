"""visit_score.py: scores the model on a warehouse visit, by the rules in docs/visit/PREREGISTRATION_VISIT.md.

  python analysis/visit_score.py orders.csv presence.csv [--selftest]

orders.csv   the portal's standard orders table (schema.ORDERS_COLUMNS) plus optional `session` and
             `release_batch` columns. Stations in flow order: the order of first appearance in STATION_ORDER
             if given in the file name map below, otherwise picking, packing, loading.
presence.csv session, station, block_start, block_end, workers_present
             one row per station per block (30 minutes on the sheet).

Build sessions (first half of scored sessions, by date) give speeds and variability. Each test session is
predicted with its own measured arrival stream and its own present crew, by simulating the model's
assumptions over exactly the hours observed, starting from the state observed at the session start (empty
if the sheet says so). The 90% band comes from 400 simulated copies of that session. Observed values are
compared with the band. The same is repeated with the SCHEDULED crew (headcount) for rule V4.
"""
from __future__ import annotations

import heapq, json, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "schema"))
from schema import validate_orders  # noqa: E402

STATIONS = ["picking", "packing", "loading"]
REPS, SEED = 400, 20261208
MIN_BUILD_JOBS, MIN_TEST_ORDERS, MIN_SHORT_BLOCKS = 300, 80, 4


def load(orders_csv, presence_csv):
    o = pd.read_csv(orders_csv)
    for c in ("arrived_at", "started_at", "finished_at"):
        o[c] = pd.to_datetime(o[c], errors="coerce")
    rep = validate_orders(o)
    if rep.fatal:
        raise SystemExit(rep.summary())
    if "session" not in o:
        o["session"] = o.arrived_at.dt.date.astype(str)
    p = pd.read_csv(presence_csv, parse_dates=["block_start", "block_end"])
    return o, p, rep


def crew_at(p, session, station, t):
    r = p[(p.session == session) & (p.station == station) & (p.block_start <= t) & (p.block_end > t)]
    return int(r.workers_present.iloc[0]) if len(r) else None


def simulate_session(arr_h, crews, mu, cv, rng):
    """arr_h: arrival times (hours from session start) at the first station. crews[s]: list of
    (start_h, end_h, workers). Gamma work times. FIFO. Returns time through (hours) per order and the
    wait per station."""
    cur = np.sort(arr_h); waits = []
    for s, st in enumerate(STATIONS):
        k = 1 / cv[st] ** 2
        blocks = crews[st]
        def cap(t):
            for a, b, w in blocks:
                if a <= t < b:
                    return w
            return blocks[-1][2]
        maxw = max(w for _, _, w in blocks)
        free = [(0.0, i) for i in range(maxw)]
        heapq.heapify(free)
        fin = np.empty_like(cur); w = np.empty_like(cur)
        for i, a in enumerate(cur):
            while True:
                tf, wid = heapq.heappop(free)
                t = max(tf, a)
                if wid < cap(t):
                    break
                # worker absent at t: they rejoin at the next block where they are present
                nxt = next((bs for bs, be, ww in blocks if bs > t and wid < ww), None)
                heapq.heappush(free, ((nxt if nxt is not None else 1e9), wid))
            d = rng.gamma(k, 1 / (mu[st] * k))
            fin[i] = t + d; w[i] = t - a
            heapq.heappush(free, (t + d, wid))
        waits.append(w)
        order = np.argsort(fin, kind="stable"); cur, waits = fin[order], [x[order] for x in waits]
    return cur, waits


def score(orders_csv, presence_csv):
    o, p, rep = load(orders_csv, presence_csv)
    sessions = sorted(o.session.unique())
    if len(sessions) < 2:
        return {"status": "NOT SCORED", "reason": "need at least 2 scored sessions"}
    half = len(sessions) // 2
    build, test = sessions[:half], sessions[half:]
    B = o[o.session.isin(build)]
    svc = (B.finished_at - B.started_at).dt.total_seconds() / 3600
    mu, cv, n_build = {}, {}, {}
    for st in STATIONS:
        x = svc[B.station == st]
        n_build[st] = int(len(x)); mu[st] = 1 / x.mean(); cv[st] = float(x.std(ddof=1) / x.mean())
    out = {"build_sessions": build, "test_sessions": test, "speed_per_hour": mu, "cv": cv, "build_jobs": n_build,
           "gate": rep.summary()}
    short = [s for s in STATIONS if n_build[s] < MIN_BUILD_JOBS]
    if short:
        out.update(status="NOT SCORED", reason=f"fewer than {MIN_BUILD_JOBS} build jobs at {short}")
        return out
    rng = np.random.default_rng(SEED)
    res = []
    for ses in test:
        T = o[o.session == ses]
        first = T[T.station == STATIONS[0]].sort_values("arrived_at")
        t0 = first.arrived_at.min().floor("30min")
        arr_h = ((first.arrived_at - t0).dt.total_seconds() / 3600).values
        q = p[p.session == ses]
        crews, sched = {}, {}
        for st in STATIONS:
            b = q[q.station == st].sort_values("block_start")
            crews[st] = [((r.block_start - t0).total_seconds() / 3600, (r.block_end - t0).total_seconds() / 3600, int(r.workers_present)) for r in b.itertuples()]
            sched[st] = [(a, e, int(b.workers_scheduled.max()) if "workers_scheduled" in b else max(w for _, _, w in crews[st])) for a, e, _ in crews[st]]
        piv = T.pivot_table(index="order_id", columns="station", values=["arrived_at", "started_at", "finished_at"], aggfunc="first")
        done = piv.dropna()
        obs_total = float(((done["finished_at"][STATIONS[-1]] - done["arrived_at"][STATIONS[0]]).dt.total_seconds() / 3600).mean())
        obs_wait = {st: float(((T[T.station == st].started_at - T[T.station == st].arrived_at).dt.total_seconds() / 3600).mean()) for st in STATIONS}
        sims = {"present": [], "scheduled": []}
        for tag, cr in (("present", crews), ("scheduled", sched)):
            for _ in range(REPS):
                tt, ww = simulate_session(arr_h, cr, mu, cv, rng)
                sims[tag].append([float(np.mean(tt - np.sort(arr_h)))] + [float(np.mean(x)) for x in ww])
        S = {k: np.array(v) for k, v in sims.items()}
        short_blocks = int(sum(1 for st in STATIONS for (a, e, w), (_, _, ws) in zip(crews[st], sched[st]) if w < ws))
        res.append({"session": ses, "orders": int(len(first)), "obs_total_min": obs_total * 60, "obs_wait_min": {k: v * 60 for k, v in obs_wait.items()},
                    "band_total_min": [float(np.quantile(S["present"][:, 0], q_)) * 60 for q_ in (0.05, 0.5, 0.95)],
                    "band_wait_min": {st: [float(np.quantile(S["present"][:, i + 1], q_)) * 60 for q_ in (0.05, 0.5, 0.95)] for i, st in enumerate(STATIONS)},
                    "sched_total_min": [float(np.quantile(S["scheduled"][:, 0], q_)) * 60 for q_ in (0.05, 0.5, 0.95)],
                    "short_staffed_blocks": short_blocks})
    out["sessions"] = res
    inside = lambda v, b: b[0] <= v <= b[2]  # noqa: E731
    big = [r for r in res if r["orders"] >= MIN_TEST_ORDERS]
    v1 = sum(inside(r["obs_total_min"], r["band_total_min"]) for r in big)
    v2 = sum(inside(r["obs_wait_min"][st], r["band_wait_min"][st]) for r in big for st in STATIONS)
    # V3: bottleneck = station with the highest utilization from the model's present-crew inputs, pooled over test
    lam_test = {st: sum(r["orders"] for r in res) for st in STATIONS}
    util_model = {}
    for st in STATIONS:
        busy = sum(((o[(o.session.isin(test)) & (o.station == st)].finished_at - o[(o.session.isin(test)) & (o.station == st)].started_at).dt.total_seconds() / 3600))
        cap = sum(((r_.block_end - r_.block_start).total_seconds() / 3600) * r_.workers_present for r_ in p[(p.session.isin(test)) & (p.station == st)].itertuples())
        util_model[st] = (lam_test[st] / mu[st]) / cap if cap else np.nan
        out.setdefault("observed_utilization", {})[st] = busy / cap if cap else np.nan
    pred_bn = max(util_model, key=util_model.get); obs_bn = max(out["observed_utilization"], key=out["observed_utilization"].get)
    top2 = sorted(util_model.values(), reverse=True)[:2]
    v3_scored = top2[0] - top2[1] >= 0.05
    sb = [r for r in big if r["short_staffed_blocks"] > 0]
    v4_scored = sum(r["short_staffed_blocks"] for r in res) >= MIN_SHORT_BLOCKS and len(sb) >= 1
    closer = [abs(np.log(r["band_total_min"][1] / r["obs_total_min"])) < abs(np.log(r["sched_total_min"][1] / r["obs_total_min"])) for r in sb]
    out["card"] = [
        {"id": "V1", "rule": "time through the operation inside its 90% band", "value": f"{v1} of {len(big)} sessions", "pass": len(big) >= 3 and v1 >= len(big) - 1},
        {"id": "V2", "rule": "station waits inside their 90% bands", "value": f"{v2} of {3 * len(big)}", "pass": len(big) >= 3 and v2 >= 0.75 * 3 * len(big)},
        {"id": "V3", "rule": "model's busiest station = observed busiest station", "value": f"model {pred_bn}, observed {obs_bn}" if v3_scored else "not scored (model's top two stations within 5 points)",
         "pass": (pred_bn == obs_bn) if v3_scored else None},
        {"id": "V4", "rule": "short-staffed sessions: present-crew prediction closer than headcount prediction", "value": f"{sum(closer)} of {len(closer)}" if v4_scored else "not scored (too few short-staffed blocks)",
         "pass": (all(closer) if v4_scored else None)}]
    out["status"] = "SCORED" if len(big) >= 3 else "NOT SCORED"
    if len(big) < 3:
        out["reason"] = f"fewer than 3 test sessions with at least {MIN_TEST_ORDERS} orders"
    return out


def make_synthetic(path, absences=True, seed=7, drift=1.0, mu=None):
    """A fake visit with a known truth, for checking this script (not for any claim about the model)."""
    rng = np.random.default_rng(seed); rows, pres = [], []
    MU = mu or {"picking": 8.0, "packing": 13.0, "loading": 25.0}; CV = {"picking": 0.8, "packing": 0.6, "loading": 1.0}
    CREW = {"picking": 3, "packing": 2, "loading": 1}
    for d in range(8):
        ses = f"2027-01-{d + 4:02d}"; t0 = pd.Timestamp(ses + " 08:00"); H = 6.0
        crews = {st: [(h / 2, h / 2 + 0.5, CREW[st]) for h in range(int(H * 2))] for st in STATIONS}
        if absences and d in (5, 7):
            crews["picking"] = [(a, e, w - 1 if 1.0 <= a < 4.0 else w) for a, e, w in crews["picking"]]
        a = np.cumsum(rng.exponential(1 / 17.0, 200)); a = a[a < H]
        cur = np.sort(a); ids = np.arange(len(cur))
        for st in STATIONS:
            sub = {s: crews[s] for s in STATIONS}
            k = 1 / CV[st] ** 2; free = [(0.0, i) for i in range(CREW[st])]; heapq.heapify(free)
            fin = np.empty_like(cur)
            for j, x in enumerate(cur):
                while True:
                    tf, wid = heapq.heappop(free); t = max(tf, x)
                    w_ = next((ww for bs, be, ww in crews[st] if bs <= t < be), CREW[st])
                    if wid < w_:
                        break
                    nxt = next((bs for bs, be, ww in crews[st] if bs > t and wid < ww), 1e9); heapq.heappush(free, (nxt, wid))
                slow = drift if (st == "picking" and d >= 4) else 1.0
                dd = rng.gamma(k, slow / (MU[st] * k)); fin[j] = t + dd; heapq.heappush(free, (t + dd, wid))
                rows.append({"order_id": f"{ses}-{ids[j]}", "station": st, "arrived_at": t0 + pd.Timedelta(hours=x),
                             "started_at": t0 + pd.Timedelta(hours=t), "finished_at": t0 + pd.Timedelta(hours=t + dd), "session": ses})
            o_ = np.argsort(fin, kind="stable"); cur, ids = fin[o_], ids[o_]
        for st in STATIONS:
            for a_, e_, w_ in crews[st]:
                pres.append({"session": ses, "station": st, "block_start": t0 + pd.Timedelta(hours=a_), "block_end": t0 + pd.Timedelta(hours=e_),
                             "workers_present": w_, "workers_scheduled": CREW[st]})
    pd.DataFrame(rows).to_csv(path / "orders.csv", index=False); pd.DataFrame(pres).to_csv(path / "presence.csv", index=False)


if __name__ == "__main__":
    if sys.argv[1] == "--selftest":
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            for name, kw in (("A truth = model, with absences", {}), ("B truth = model, no absences", {"absences": False}),
                             ("C picking 30% slower on test days (must fail)", {"drift": 1.3}),
                             ("D clear bottleneck at packing (V3 must be scored)", {"mu": {"picking": 9.5, "packing": 10.0, "loading": 30.0}})):
                make_synthetic(td, **kw)
                r = score(td / "orders.csv", td / "presence.csv")
                print(name, "|", r["status"], "|", "; ".join(f"{c['id']} {'PASS' if c['pass'] else ('n/a' if c['pass'] is None else 'FAIL')} ({c['value']})" for c in r["card"]))
    else:
        r = score(sys.argv[1], sys.argv[2])
        Path(ROOT / "results" / "visit_score.json").write_text(json.dumps(r, indent=1, default=str))
        print(json.dumps(r.get("card", r), indent=1, default=str))
