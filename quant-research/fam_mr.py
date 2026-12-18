"""Family MR: long-only mean reversion on crypto, daily closes.

Rules (per-asset state machine with hysteresis, evaluated on every close, causal):
  RSI  : Wilder RSI(n); flat->long when RSI < lo; long->flat when RSI > hi
  BB   : flat->long when close < SMA(n) - k*std(n) (population std); long->flat when close > SMA(n)
Trend filter: none | ma200 (new entries only when close > SMA(200); exits unaffected)
Weighting: BTC | ETH | crypto_slots (1/N_alive per long coin) | crypto_active (equal weight among long coins, cap 0.5)
Costs / lag / leverage / rebalance schedule are all applied by engine.run_grid.
"""
import itertools
import numpy as np, pandas as pd
from numba import njit
import engine

NAME = "MR"
CRYPTO = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]
REBALS = ["D", "W0", "W2", "W4", "ME"]
RSI_GRID = [("RSI", n, lo, hi, np.nan) for n in (2, 3, 5, 14) for lo in (10, 20, 30) for hi in (50, 70)]
BB_GRID = [("BB", n, np.nan, np.nan, k) for n in (10, 20) for k in (1.5, 2.0, 2.5)]
RULES = RSI_GRID + BB_GRID
TRENDS = ["none", "ma200"]
UNIVERSES = ["BTC", "ETH", "crypto_slots", "crypto_active"]


def wilder_rsi(P, n):
    """Wilder RSI on each column. First value needs n price changes (n+1 closes)."""
    d = P.diff()
    up = d.clip(lower=0.0)
    dn = (-d).clip(lower=0.0)
    au = up.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    ad = dn.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rsi = 100.0 * au / (au + ad)
    rsi = rsi.where((au + ad) > 0, 50.0)          # perfectly flat price -> neutral
    return rsi.where(au.notna() & ad.notna())


@njit(cache=True)
def _state(entry, exit_, valid):
    """flat->long on entry, long->flat on exit; forced flat while not valid. One transition per bar."""
    T, N = entry.shape
    S = np.zeros((T, N))
    for j in range(N):
        s = False
        for t in range(T):
            if not valid[t, j]:
                s = False
            elif s:
                if exit_[t, j]:
                    s = False
            else:
                if entry[t, j]:
                    s = True
            S[t, j] = 1.0 if s else 0.0
    return S


def long_state(Pc, rule, n, lo, hi, k, trend):
    """Pc: closes of the crypto columns. Returns (T, len(cols)) 0/1 long state using closes <= t only."""
    n = int(n)
    if rule == "RSI":
        ind = wilder_rsi(Pc, n)
        entry = ind < lo
        exit_ = ind > hi
        valid = ind.notna() & Pc.notna()
    else:
        ma = Pc.rolling(n, min_periods=n).mean()
        sd = Pc.rolling(n, min_periods=n).std(ddof=0)
        entry = Pc < (ma - k * sd)
        exit_ = Pc > ma
        valid = ma.notna() & sd.notna() & Pc.notna()
    if trend == "ma200":
        ma200 = Pc.rolling(200, min_periods=200).mean()
        entry = entry & (Pc > ma200)              # NaN ma200 -> False -> no entry before 200 closes
    return _state(np.ascontiguousarray(entry.values, dtype=np.bool_),
                  np.ascontiguousarray(exit_.values, dtype=np.bool_),
                  np.ascontiguousarray(valid.values, dtype=np.bool_))


def build(P, rule, n, lo, hi, k, trend, universe):
    """P: full price DataFrame (any columns incl. the crypto ones). Returns B (T x P.shape[1])."""
    cols = [c for c in CRYPTO if c in P.columns]
    Pc = P[cols]
    S = long_state(Pc, rule, n, lo, hi, k, trend)
    alive = Pc.notna().values
    S = S * alive
    W = np.zeros_like(S)
    if universe in ("BTC", "ETH"):
        j = cols.index(universe)
        W[:, j] = S[:, j]
    elif universe == "crypto_slots":
        na = alive.sum(1)
        W = S / np.maximum(na, 1)[:, None]
    elif universe == "crypto_active":
        nl = S.sum(1)
        w = np.where(nl >= 2, 1.0 / np.maximum(nl, 1), np.where(nl == 1, 0.5, 0.0))
        W = S * w[:, None]
    else:
        raise ValueError(universe)
    B = np.zeros(P.shape)
    idx = [P.columns.get_loc(c) for c in cols]
    B[:, idx] = W
    return B


def base_signal(D, row):
    """Rebuild B from one cfg row (dict / Series)."""
    f = lambda x: float(x) if x is not None and not pd.isna(x) else np.nan
    return build(D["P"], row["rule"], int(row["n"]), f(row.get("lo")), f(row.get("hi")), f(row.get("k")),
                 row["trend"], row["universe"])


def describe(rule, n, lo, hi, k, trend, universe):
    if rule == "RSI":
        r = f"Wilder RSI({n}) on daily closes: enter long when RSI<{lo:g}, exit when RSI>{hi:g}"
    else:
        r = f"Bollinger({n},{k:g}) on daily closes: enter long when close<SMA{n}-{k:g}*std{n}, exit when close>SMA{n}"
    tf = "no trend filter" if trend == "none" else "new entries only when close>SMA200 (exits unaffected)"
    u = {"BTC": "BTC only, weight 1 when long",
         "ETH": "ETH only, weight 1 when long",
         "crypto_slots": "10 crypto, each long coin gets 1/N_alive, rest cash",
         "crypto_active": "10 crypto, equal weight among coins currently long, max 0.5 per coin"}[universe]
    return f"MR {r}; {tf}; {u}; calendar-day lookbacks, long-only"


def main():
    D = engine.load()
    assert [c for c in CRYPTO if c in D["assets"]] == CRYPTO
    chunks, rows = [], []
    for (rule, n, lo, hi, k), trend, uni in itertools.product(RULES, TRENDS, UNIVERSES):
        fn = lambda P: build(P, rule, n, lo, hi, k, trend, uni)
        engine.check_no_lookahead(fn, D)                                   # every single base signal
        engine.check_no_lookahead(fn, D, cut=int(len(D["P"]) * 0.6))
        B = fn(D["P"])
        assert B[:, [D["assets"].index(a) for a in D["trad"]]].sum() == 0
        assert not (np.isnan(D["P"].values) & (B > 0)).any()
        rets, meta = engine.run_grid(D, B, rebals=REBALS)
        chunks.append(rets)
        base = describe(rule, n, lo, hi, k, trend, uni)
        for m in meta:
            rows.append(dict(family=NAME, rule=rule, n=n, lo=lo, hi=hi, k=k, trend=trend, universe=uni,
                             time_in_mkt=float((B.sum(1) > 0).mean()), **m,
                             desc=f"{base} | {m['lev']} | rebal {m['rebal']}"))
    rets = np.concatenate(chunks, axis=0)
    cfg = pd.DataFrame(rows)
    print("look-ahead test passed for all", len(chunks), "base signals")
    engine.save_family(NAME, rets, cfg)


if __name__ == "__main__":
    main()
