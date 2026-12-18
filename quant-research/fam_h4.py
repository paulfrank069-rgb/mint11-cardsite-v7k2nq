"""Families H4TREND and H4MR: per-coin trend / mean-reversion rules on 4-HOUR crypto bars.

Base signal B (Tbar x 10) uses 4h closes up to and including bar t (no shift). The engine does execution lag
(next 4h bar close), fees, borrow, leverage, vol targeting and the two schedules (every bar / once a day at the UTC daily close).
All lookbacks are in 4h bars. A rule cannot fire on a coin until the coin has the full lookback of history.
N_alive = number of coins with a price at bar t.
"""
import sys, time
import numpy as np, pandas as pd
from numba import njit
import engine

MA_PAIRS = [(1, 30), (1, 60), (1, 120), (1, 300), (6, 30), (12, 60), (30, 120), (60, 300), (120, 600)]
DON_N = [30, 60, 120, 330]
TREND_UNIV = ["BTC", "ETH", "SOL", "crypto_slots", "crypto_active_ew", "btceth_slots"]
RSI_N, RSI_LO, RSI_HI = [2, 6, 14], [10, 20, 30], [50, 70]
BB_N, BB_K = [20, 60], [2.0, 2.5, 3.0]
MR_UNIV = ["BTC", "ETH", "crypto_slots", "crypto_active"]
TF_BARS = 1200


@njit(cache=True)
def _state(enter, exit_, valid):
    """Causal hysteresis: off->on when enter[t], on->off when exit_[t]; forced off while not valid."""
    T, N = enter.shape
    on = np.zeros((T, N), dtype=np.bool_)
    for j in range(N):
        s = False
        for t in range(T):
            if not valid[t, j]:
                s = False
            elif s:
                if exit_[t, j]:
                    s = False
            elif enter[t, j]:
                s = True
            on[t, j] = s
    return on


def _sma(P, n):
    return P.rolling(n, min_periods=n).mean()


# ---------------------------------------------------------------- rules -> boolean ON matrix (T x N)
def on_ma(P, fast, slow):
    f = P if fast == 1 else _sma(P, fast)
    s = _sma(P, slow)
    return ((f > s) & s.notna() & P.notna()).values


def on_donchian(P, n):
    hi = P.rolling(n, min_periods=n).max()
    lo = P.rolling(n // 2, min_periods=n // 2).min()
    valid = (hi.notna() & P.notna()).values
    return _state((P >= hi).values & valid, (P <= lo).values, valid)


def rsi_wilder(P, n):
    d = P.diff()
    up = d.clip(lower=0).ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    dn = (-d).clip(lower=0).ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    return 100.0 - 100.0 / (1.0 + up / dn.replace(0.0, np.nan)).where(dn > 0, np.inf)


def _trend_ok(P, tf):
    if not tf:
        return np.ones(P.shape, dtype=np.bool_)
    s = _sma(P, TF_BARS)
    return ((P > s) & s.notna()).values


def on_rsi(P, n, lo, hi, tf):
    r = rsi_wilder(P, n)
    valid = (r.notna() & P.notna()).values
    return _state((r < lo).values & valid & _trend_ok(P, tf), (r > hi).values, valid)


def on_boll(P, n, k, tf):
    m = _sma(P, n)
    sd = P.rolling(n, min_periods=n).std(ddof=0)
    valid = (m.notna() & sd.notna() & P.notna()).values
    return _state((P < m - k * sd).values & valid & _trend_ok(P, tf), (P > m).values, valid)


# ---------------------------------------------------------------- ON matrix -> weights
def weights(P, on, univ):
    cols = list(P.columns)
    on = on.astype(np.float64)
    B = np.zeros(on.shape)
    if univ in cols:
        j = cols.index(univ)
        B[:, j] = on[:, j]
    elif univ == "btceth_slots":
        for c in ("BTC", "ETH"):
            j = cols.index(c)
            B[:, j] = 0.5 * on[:, j]
    elif univ == "crypto_slots":
        alive = P.notna().values.sum(1)
        B = on / np.maximum(alive, 1)[:, None]
    elif univ in ("crypto_active_ew", "crypto_active"):
        k = on.sum(1)
        w = 1.0 / np.maximum(k, 1)
        if univ == "crypto_active":
            w = np.minimum(w, 0.5)
        B = on * w[:, None]
    else:
        raise ValueError(univ)
    return B


def build(P, rule, univ, **p):
    if rule == "ma":
        on = on_ma(P, int(p["fast"]), int(p["slow"]))
    elif rule == "donchian":
        on = on_donchian(P, int(p["n"]))
    elif rule == "rsi":
        on = on_rsi(P, int(p["n"]), float(p["lo"]), float(p["hi"]), bool(p["tf"]))
    elif rule == "boll":
        on = on_boll(P, int(p["n"]), float(p["k"]), bool(p["tf"]))
    else:
        raise ValueError(rule)
    return weights(P, on, univ)


def base_signal(D4, row):
    """Rebuild the 4h base signal B (Tbar x 10) from one cfg row (dict / Series). D4 = engine.load_4h()."""
    row = dict(row)
    keys = {"ma": ("fast", "slow"), "donchian": ("n",), "rsi": ("n", "lo", "hi", "tf"), "boll": ("n", "k", "tf")}[row["rule"]]
    return build(D4["P"], row["rule"], row["univ"], **{k: row[k] for k in keys})


UNIV_DESC = {
    "BTC": "BTC only, 100% when ON else cash", "ETH": "ETH only, 100% when ON else cash", "SOL": "SOL only, 100% when ON else cash",
    "crypto_slots": "10 coins, each ON coin gets 1/N_alive (N_alive = coins listed at t), rest cash",
    "crypto_active_ew": "10 coins, equal weight among ON coins (fully invested if any ON)",
    "crypto_active": "10 coins, equal weight among ON coins capped at 50% per coin",
    "btceth_slots": "BTC and ETH, 50% each when ON, rest cash"}
RB_DESC = {"BAR": "rebal every 4h bar", "D": "rebal once a day at the UTC daily close (bar opening 20:00)"}


def rule_desc(rule, p):
    tf = " | new entries only when close > SMA(1200 bars)" if p.get("tf") else ""
    if rule == "ma":
        f = "close" if p["fast"] == 1 else f"SMA({p['fast']})"
        return f"4h TREND MA: long when {f} > SMA({p['slow']}) (4h bars)"
    if rule == "donchian":
        return (f"4h TREND Donchian: enter when close >= highest close of last {p['n']} bars (incl. current), "
                f"exit when close <= lowest close of last {p['n'] // 2} bars")
    if rule == "rsi":
        return f"4h MR RSI: Wilder RSI({p['n']}) enter < {p['lo']:g}, exit > {p['hi']:g}, long-only{tf}"
    return (f"4h MR Bollinger: enter close < SMA({p['n']}) - {p['k']:g}*std({p['n']}, ddof=0), exit close > SMA({p['n']}), long-only{tf}")


def grid(fam):
    out = []
    if fam == "H4TREND":
        for f, s in MA_PAIRS:
            out.append(("ma", dict(fast=f, slow=s)))
        for n in DON_N:
            out.append(("donchian", dict(n=n)))
        return out, TREND_UNIV
    for tf in (0, 1):
        for n in RSI_N:
            for lo in RSI_LO:
                for hi in RSI_HI:
                    out.append(("rsi", dict(n=n, lo=lo, hi=hi, tf=tf)))
        for n in BB_N:
            for k in BB_K:
                out.append(("boll", dict(n=n, k=k, tf=tf)))
    return out, MR_UNIV


def run_family(fam, D4, daily_dates):
    rules, univs = grid(fam)
    chunks, rows = [], []
    t0 = time.time()
    for rule, p in rules:
        for u in univs:
            engine.check_no_lookahead(lambda P: build(P, rule, u, **p), D4)
            B = build(D4["P"], rule, u, **p)
            assert not (np.isnan(D4["P"].values) & (B > 0)).any()
            rb, meta = engine.run_grid(D4, B, rebals=engine.REBALS_4H, bars_per_day=6)
            chunks.append(engine.to_daily(rb, D4["dates"], daily_dates))
            base = f"{rule_desc(rule, p)} | {UNIV_DESC[u]}"
            for m in meta:
                rows.append(dict(family=fam, rule=rule, univ=u, fast=p.get("fast"), slow=p.get("slow"), n=p.get("n"),
                                 lo=p.get("lo"), hi=p.get("hi"), k=p.get("k"), tf=p.get("tf", 0),
                                 frac_bars_invested=float((B.sum(1) > 0).mean()), **m,
                                 desc=f"{base} | {m['lev']} | {RB_DESC[m['rebal']]}"))
    rets = np.concatenate(chunks)
    cfg = pd.DataFrame(rows)
    print(f"{fam}: {len(rules)} rules x {len(univs)} universes = {len(rules) * len(univs)} base signals, "
          f"{len(cfg)} configs, look-ahead test passed for all, {time.time() - t0:.0f}s")
    engine.save_family(fam, rets, cfg)
    return rets, cfg


if __name__ == "__main__":
    D4 = engine.load_4h()
    dd = engine.load()["dates"]
    for fam in (sys.argv[1:] or ["H4TREND", "H4MR"]):
        run_family(fam, D4, dd)
