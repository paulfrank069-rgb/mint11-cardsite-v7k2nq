"""Extension `event`: event-driven rules on the broad point-in-time Binance USDT altcoin panel (x_alts), daily bars.
Families EVLIST (new listings long/short), EVVOL (volume+price breakout, continuation/fade), EVCRASH (crash rebound),
EVHIGH (first n-day-high breakout). Grid fixed before looking at results.

Timing (engine convention): B[t] uses data <= close t, is traded at close t+1. An event flagged on row t therefore enters at
close t+1 and is held h daily bars. EVLIST: for d in {3,7} the flag is raised on listing day d-1 so the entry IS the close of
listing day d; for d=1 this is impossible from price data (needs the listing announcement), so d=1 flags on day 1 and enters at
the close of day 2 (the close-of-day-1 entry is covered only in the event-study table, labelled "needs announcement").
Slots: each event gets 1/S of equity, max S concurrent, events on a coin already held are ignored, surplus events dropped
(highest volume first). A position is dropped when the coin stops trading.
"""
import numpy as np, pandas as pd
from numba import njit
import engine as E
import x_alts as A

LEVS6 = A.LEVS6
BIG = 10 ** 6


@njit(cache=True)
def alloc(ev, prio, exitm, valid, h, S, sign):
    T, N = ev.shape
    B = np.zeros((T, N))
    coin = -np.ones(S, dtype=np.int64); rem = np.zeros(S, dtype=np.int64)
    held = np.zeros(N, dtype=np.bool_)
    for t in range(T):
        nfree = 0
        for s in range(S):
            j = coin[s]
            if j >= 0:
                if rem[s] <= 0 or exitm[t, j] or not valid[t, j]:
                    held[j] = False; coin[s] = -1
                else:
                    rem[s] -= 1
            if coin[s] < 0:
                nfree += 1
        if nfree > 0:
            cand = np.where(ev[t] & ~held & valid[t])[0]
            if len(cand) > 0:
                order = np.argsort(-prio[t][cand])
                k = 0
                for s in range(S):
                    if coin[s] < 0 and k < len(order):
                        j = cand[order[k]]; k += 1
                        coin[s] = j; rem[s] = h - 1; held[j] = True
        for s in range(S):
            if coin[s] >= 0:
                B[t, coin[s]] = sign / S
    return B


def prep(P):
    pp = A.prep(P)
    Q = A._Q.reindex(P.index)
    v = P.notna()
    pp["Q"] = Q; pp["valid"] = v
    pp["r1"] = P.pct_change(fill_method=None)
    pp["nvalid"] = v.cumsum()
    first_ever = (pp["nvalid"] == pp["age"])                       # never had a gap -> first listing run
    not_initial = ~v.iloc[0]                                        # coins already trading on the first panel day are not listings
    pp["newrun"] = first_ever & not_initial.values[None, :]
    pp["qmed_prev"] = Q.shift(1).rolling(30, min_periods=30).median()
    return pp


def ev_list(P, pp, d):
    a = 1 if d == 1 else d - 1
    return ((pp["age"] == a) & pp["newrun"] & pp["valid"]).values, pp["Q"].fillna(0).values


def ev_vol(P, pp, m, r, N):
    e = (pp["Q"] > m * pp["qmed_prev"]) & (pp["r1"] > r) & (pp["vrank"] <= N)
    return e.values, pp["mv"].fillna(0).values


def ev_crash(P, pp, k, x, idio, N):
    rk = P / P.shift(k) - 1
    e = (rk < -x) & (pp["vrank"] <= N) & (pp["age"] >= 60 + k)
    if idio:
        e = e & ((P["BTC"] / P["BTC"].shift(k) - 1) > -0.05).values[:, None]
    return e.values, pp["mv"].fillna(0).values


def ev_high(P, pp, n, N):
    nh = (P >= P.rolling(n, min_periods=n).max()) & pp["valid"]
    prior = nh.shift(1).rolling(30, min_periods=1).sum().fillna(0) > 0
    e = nh & ~prior & (pp["vrank"] <= N)
    return e.values, pp["mv"].fillna(0).values


def events(P, s, pp):
    f = s["fam"]
    if f == "EVLIST": return ev_list(P, pp, s["d"])
    if f == "EVVOL": return ev_vol(P, pp, s["m"], s["r"], s["N"])
    if f == "EVCRASH": return ev_crash(P, pp, s["k"], s["x"], s["idio"], s["N"])
    return ev_high(P, pp, s["n"], s["N"])


def build(P, s, pp=None):
    pp = pp or prep(P)
    ev, prio = events(P, s, pp)
    valid = pp["valid"].values
    if s["fam"] == "EVHIGH" and s["h"] == "sma":
        exitm = (P < P.rolling(20, min_periods=20).mean()).values; h = BIG
    else:
        exitm = np.zeros(ev.shape, dtype=np.bool_); h = int(s["h"])
    return alloc(ev, prio, exitm, valid, h, s["S"], float(s["side"]))


def specs():
    S = {"EVLIST": [], "EVVOL": [], "EVCRASH": [], "EVHIGH": []}
    for d in (1, 3, 7):
        for h in (3, 10, 30):
            for side in (1, -1):
                for sl in (5, 10):
                    S["EVLIST"].append(dict(fam="EVLIST", d=d, h=h, side=side, S=sl, N=0,
                        desc=f"new Binance USDT listing: {'buy' if side > 0 else 'short'} at close of listing day {2 if d == 1 else d}"
                             f"{' (grid d=1: flagged on day 1, earliest executable close)' if d == 1 else ''}, hold {h}d, slot 1/{sl}, max {sl} concurrent (highest volume first)"))
    for m in (3, 5, 10):
        for r in (0.10, 0.20):
            for h in (1, 3, 7):
                for side in (1, -1):
                    for N in (50, 200):
                        S["EVVOL"].append(dict(fam="EVVOL", m=m, r=r, h=h, side=side, N=N, S=10,
                            desc=f"top{N}-by-volume coin with day quote volume > {m}x prior-30d median and day return > {r:.0%}: "
                                 f"{'long (continuation)' if side > 0 else 'short (fade)'} from next close for {h}d, slot 1/10"))
    for k in (1, 3):
        for x in (0.15, 0.25, 0.35):
            for h in (1, 3, 7):
                for idio in (0, 1):
                    for N in (50, 200):
                        S["EVCRASH"].append(dict(fam="EVCRASH", k=k, x=x, h=h, idio=idio, N=N, S=10, side=1,
                            desc=f"top{N}-by-volume coin with {k}d return < -{x:.0%}" + (f" while BTC {k}d return > -5%" if idio else "")
                                 + f": long from next close for {h}d, slot 1/10"))
    for n in (90, 180, 365):
        for h in (5, 20, 60, "sma"):
            for N in (50, 200):
                for sl in (5, 10):
                    S["EVHIGH"].append(dict(fam="EVHIGH", n=n, h=h, N=N, S=sl, side=1,
                        desc=f"top{N}-by-volume coin closes at a new {n}d high, first in 30d: long from next close "
                             + ("until it closes below SMA20" if h == "sma" else f"for {h}d") + f", slot 1/{sl}"))
    return S


def run(D, pp, S, fee=None):
    """returns dict fam -> (rets on common calendar, cfg)"""
    P = D["P"]
    daily = E.load()["dates"]; pos = daily.get_indexer(D["dates"]); assert (pos >= 0).all()
    old = E.FEE
    if fee is not None: E.FEE = fee
    res = {}
    for fam, sl in S.items():
        out = np.zeros((len(sl) * len(LEVS6), len(daily)), dtype=np.float32); rows = []; c = 0
        for s in sl:
            r, meta = E.run_grid(D, build(P, s, pp), levs=LEVS6, rebals=["D"])
            out[c:c + len(meta), pos] = r; c += len(meta)
            for m in meta:
                rows.append(dict({k: v for k, v in s.items() if k != "desc"}, **m, desc=f"{fam} {s['desc']} | {m['lev']} | rebal D"))
        res[fam] = (out, pd.DataFrame(rows))
    E.FEE = old
    return res


if __name__ == "__main__":
    D = A.load(); P = D["P"]
    S = specs()
    print({k: len(v) for k, v in S.items()}, "x", len(LEVS6))
    n = 0
    for fam, sl in S.items():
        tests = sl[::max(1, len(sl) // 12)]
        if fam == "EVHIGH": tests = tests + [s for s in sl if s["h"] == "sma"][:3]
        for cut in (None, int(len(P) * 0.5), int(len(P) * 0.97)):
            for s in tests:
                E.check_no_lookahead(lambda X, s=s: build(X, s), D, cut=cut); n += 1
    print("look-ahead check passed:", n, "builds")
    pp = prep(P)
    for fam, (out, cfg) in run(D, pp, S).items():
        E.save_family(fam, out, cfg)
