"""Indicator league table + cut-loss (stop-loss) overlays.  Families INDLO / INDLS / INDSTOP.

Grid fixed BEFORE looking at any result (declared here):
 17 indicators x 3 pre-declared parameter sets (index 0 = "standard", 1 = faster, 2 = slower).
 Each indicator = independent long machine L and short machine S on one asset's own bars
 (SPY/GLD: exchange days only; coins: every bar).  long/flat = L, long/short = L - S.
 Books: 4h: BTC, ETH, SOL, 10-coin 1/N slots;  daily: BTC, ETH, SPY, GLD, 12-asset 1/N slots.
 Stops (Part B) wrap the STANDARD long machine: evaluated on bar closes, executed by the engine one bar later.
"""
import sys, time
import numpy as np, pandas as pd
from numba import njit
import engine as E

LEVS = [("fix", 1.0, 1.0), ("vt", 0.4, 3.0), ("vt", 0.8, 3.0)]

# ------------------------------------------------------------------ primitives (all causal)
def sma(x, n): return pd.Series(x).rolling(n, min_periods=n).mean().values
def std(x, n): return pd.Series(x).rolling(n, min_periods=n).std(ddof=0).values
def rmax(x, n): return pd.Series(x).rolling(n, min_periods=n).max().values
def rmin(x, n): return pd.Series(x).rolling(n, min_periods=n).min().values
def prev(x):
    y = np.empty_like(x); y[0] = np.nan; y[1:] = x[:-1]; return y
def lag(x, k):
    y = np.full_like(x, np.nan)
    if k < len(x): y[k:] = x[:-k]
    return y

@njit(cache=True)
def ema(x, n):
    a = 2.0 / (n + 1.0); y = np.empty(len(x)); y[0] = x[0]
    for t in range(1, len(x)):
        y[t] = y[t - 1] + a * (x[t] - y[t - 1])
    return y

@njit(cache=True)
def wilder(x, n):
    """Wilder smoothing (alpha = 1/n), seeded with the simple mean of the first n values. NaN before."""
    y = np.full(len(x), np.nan)
    if len(x) < n: return y
    s = 0.0
    for t in range(n): s += x[t]
    y[n - 1] = s / n
    for t in range(n, len(x)):
        y[t] = (y[t - 1] * (n - 1) + x[t]) / n
    return y

def true_range(H, L, C):
    pc = prev(C); pc[0] = C[0]
    return np.maximum(H - L, np.maximum(np.abs(H - pc), np.abs(L - pc)))

def atr(H, L, C, n): return wilder(true_range(H, L, C), n)

def rsi(C, n):
    d = np.diff(C, prepend=C[0])
    up = wilder(np.maximum(d, 0), n); dn = wilder(np.maximum(-d, 0), n)
    return 100.0 * up / np.maximum(up + dn, 1e-300)

def adx(H, L, C, n):
    um = np.diff(H, prepend=H[0]); dm = -np.diff(L, prepend=L[0])
    pdm = np.where((um > dm) & (um > 0), um, 0.0); mdm = np.where((dm > um) & (dm > 0), dm, 0.0)
    a = wilder(true_range(H, L, C), n)
    pdi = 100 * wilder(pdm, n) / np.maximum(a, 1e-300); mdi = 100 * wilder(mdm, n) / np.maximum(a, 1e-300)
    dx = 100 * np.abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-300)
    out = np.full(len(C), np.nan)
    ok = ~np.isnan(dx)
    if ok.sum() >= n:
        out[ok] = wilder(dx[ok], n)
    return out

@njit(cache=True)
def latch(ent, ex):
    """state machine: off -> on when ent[t]; on -> off when ex[t] (exit checked first, no same-bar re-entry)."""
    s = np.zeros(len(ent), dtype=np.int8); on = False
    for t in range(len(ent)):
        if on:
            if ex[t]: on = False
        elif ent[t]:
            on = True
        s[t] = on
    return s

@njit(cache=True)
def supertrend(H, L, C, A, m):
    T = len(C); d = np.zeros(T, dtype=np.int8); fu = 0.0; fl = 0.0; started = False; cur = 1
    for t in range(T):
        if np.isnan(A[t]): continue
        mid = 0.5 * (H[t] + L[t]); bu = mid + m * A[t]; bl = mid - m * A[t]
        if not started:
            fu = bu; fl = bl; started = True; cur = 1 if C[t] >= mid else -1
        else:
            nfu = bu if (bu < fu or C[t - 1] > fu) else fu
            nfl = bl if (bl > fl or C[t - 1] < fl) else fl
            if cur == 1 and C[t] < nfl: cur = -1
            elif cur == -1 and C[t] > nfu: cur = 1
            fu = nfu; fl = nfl
        d[t] = cur
    return d

@njit(cache=True)
def atr_trail(C, ent_long, ent_short, A, k):
    """long: enter on ent_long, exit when close < highest close since entry - k*ATR. short mirrored. independent."""
    T = len(C); Ls = np.zeros(T, dtype=np.int8); Ss = np.zeros(T, dtype=np.int8)
    lon = False; son = False; hi = 0.0; lo = 0.0
    for t in range(T):
        if lon:
            if C[t] > hi: hi = C[t]
            if C[t] < hi - k * A[t]: lon = False
        elif ent_long[t] and not np.isnan(A[t]):
            lon = True; hi = C[t]
        if son:
            if C[t] < lo: lo = C[t]
            if C[t] > lo + k * A[t]: son = False
        elif ent_short[t] and not np.isnan(A[t]):
            son = True; lo = C[t]
        Ls[t] = lon; Ss[t] = son
    return Ls, Ss

@njit(cache=True)
def psar(H, L, af0, afmax):
    """Wilder parabolic SAR. Returns direction (+1/-1) known at the close of each bar."""
    T = len(H); d = np.zeros(T, dtype=np.int8)
    if T < 2: return d
    up = H[1] >= H[0]
    sar = L[0] if up else H[0]; ep = H[1] if up else L[1]; af = af0
    d[1] = 1 if up else -1
    for t in range(2, T):
        sar = sar + af * (ep - sar)
        if up:
            sar = min(sar, L[t - 1], L[t - 2])
            if L[t] < sar:
                up = False; sar = ep; ep = L[t]; af = af0
            elif H[t] > ep:
                ep = H[t]; af = min(af + af0, afmax)
        else:
            sar = max(sar, H[t - 1], H[t - 2])
            if H[t] > sar:
                up = True; sar = ep; ep = H[t]; af = af0
            elif L[t] < ep:
                ep = L[t]; af = min(af + af0, afmax)
        d[t] = 1 if up else -1
    return d

i8 = lambda b: np.asarray(b, dtype=np.int8)

# ------------------------------------------------------------------ the 17 indicators: fn(H,L,C,param) -> (L, S, text)
def f_smax(H, L, C, p):
    a, b = sma(C, p[0]), sma(C, p[1]); return i8(a > b), i8(a < b)
def f_emax(H, L, C, p):
    a, b = ema(C, p[0]), ema(C, p[1]); w = np.arange(len(C)) >= p[1]; return i8((a > b) & w), i8((a < b) & w)
def f_psma(H, L, C, p):
    a = sma(C, p); return i8(C > a), i8(C < a)
def f_macd(H, L, C, p):
    m = ema(C, p[0]) - ema(C, p[1]); s = ema(m, p[2]); w = np.arange(len(C)) >= p[1] + p[2]
    return i8((m > s) & w), i8((m < s) & w)
def f_rsit(H, L, C, p):
    r = rsi(C, p); return i8(r > 50), i8(r < 50)
def f_rsimr(H, L, C, p):
    r = rsi(C, p); return latch(r < 30, r > 70), latch(r > 70, r < 30)
def f_bbbo(H, L, C, p):
    m, s = sma(C, p), std(C, p); return latch(C > m + 2 * s, C < m), latch(C < m - 2 * s, C > m)
def f_bbmr(H, L, C, p):
    m, s = sma(C, p), std(C, p); return latch(C < m - 2 * s, C >= m), latch(C > m + 2 * s, C <= m)
def f_don(H, L, C, p):
    return (latch(C > prev(rmax(H, p[0])), C < prev(rmin(L, p[1]))),
            latch(C < prev(rmin(L, p[0])), C > prev(rmax(H, p[1]))))
def f_st(H, L, C, p):
    d = supertrend(H, L, C, atr(H, L, C, p[0]), float(p[1])); return i8(d == 1), i8(d == -1)
def f_adx(H, L, C, p):
    a, m = adx(H, L, C, 14), sma(C, 50); return i8((C > m) & (a > p)), i8((C < m) & (a > p))
def f_stoch(H, L, C, p):
    hh, ll = rmax(H, p), rmin(L, p); k = 100 * (C - ll) / np.maximum(hh - ll, 1e-300); d = sma(k, 3)
    return i8((k > d) & (k > 50)), i8((k < d) & (k < 50))
def f_ichi(H, L, C, p):
    mid = lambda n: 0.5 * (rmax(H, n) + rmin(L, n))
    tk, kj = mid(p[0]), mid(p[1]); sa, sb = lag(0.5 * (tk + kj), p[1]), lag(mid(p[2]), p[1])
    return i8((C > np.maximum(sa, sb)) & (tk > kj)), i8((C < np.minimum(sa, sb)) & (tk < kj))
def f_atrt(H, L, C, p):
    return atr_trail(C, C > prev(rmax(H, 20)), C < prev(rmin(L, 20)), atr(H, L, C, 14), float(p))
def f_tsmom(H, L, C, p):
    r = C / lag(C, p) - 1; return i8(r > 0), i8(r < 0)
def f_kelt(H, L, C, p):
    m, a = ema(C, 20), atr(H, L, C, 10)
    return latch(C > m + p * a, C < m), latch(C < m - p * a, C > m)
def f_sar(H, L, C, p):
    d = psar(H, L, p[0], p[1]); return i8(d == 1), i8(d == -1)

# name -> (fn, [standard, faster, slower], rule text template)
IND = {
 "SMAX":  (f_smax, [(20, 100), (10, 50), (50, 200)], "SMA cross: long when SMA{0[0]} > SMA{0[1]} (short when below)"),
 "EMAX":  (f_emax, [(20, 50), (12, 26), (50, 200)], "EMA cross: long when EMA{0[0]} > EMA{0[1]} (short when below)"),
 "PSMA":  (f_psma, [100, 50, 200], "price vs SMA: long when close > SMA{0} (short when below)"),
 "MACD":  (f_macd, [(12, 26, 9), (6, 13, 5), (24, 52, 18)], "MACD{0}: long when MACD line > signal line (short when below)"),
 "RSIT":  (f_rsit, [14, 7, 28], "RSI trend: long when RSI{0} > 50 (short when < 50)"),
 "RSIMR": (f_rsimr, [14, 7, 28], "RSI mean-reversion: buy when RSI{0} < 30, hold until RSI > 70 (short: sell > 70, cover < 30)"),
 "BBBO":  (f_bbbo, [20, 10, 50], "Bollinger breakout: buy close > SMA{0}+2sd, exit close < SMA{0} (short mirrored)"),
 "BBMR":  (f_bbmr, [20, 10, 50], "Bollinger mean-reversion: buy close < SMA{0}-2sd, exit close >= SMA{0} (short mirrored)"),
 "DON":   (f_don, [(55, 20), (20, 10), (100, 50)], "Donchian: buy close > prior {0[0]}-bar high, exit close < prior {0[1]}-bar low (short mirrored)"),
 "ST":    (f_st, [(10, 3), (10, 2), (20, 4)], "Supertrend ATR{0[0]} x {0[1]}: long while supertrend is up (short while down)"),
 "ADX":   (f_adx, [25, 20, 30], "ADX trend: long when close > SMA50 and ADX14 > {0} (short when close < SMA50 and ADX14 > {0})"),
 "STOCH": (f_stoch, [14, 7, 28], "Stochastic({0},3): long when %K > %D and %K > 50 (short when %K < %D and %K < 50)"),
 "ICHI":  (f_ichi, [(9, 26, 52), (5, 13, 26), (18, 52, 104)], "Ichimoku {0}: long when close above cloud and tenkan > kijun (short when below cloud and tenkan < kijun)"),
 "ATRT":  (f_atrt, [3.0, 2.0, 4.0], "ATR trailing trend: buy close > prior 20-bar high, exit close < highest close since entry - {0} x ATR14 (short mirrored)"),
 "TSMOM": (f_tsmom, [90, 30, 180], "time-series momentum: long when {0}-bar return > 0 (short when < 0)"),
 "KELT":  (f_kelt, [2.0, 1.5, 3.0], "Keltner breakout: buy close > EMA20 + {0} x ATR10, exit close < EMA20 (short mirrored)"),
 "PSAR":  (f_sar, [(0.02, 0.2), (0.04, 0.4), (0.01, 0.1)], "Parabolic SAR (step {0[0]}, max {0[1]}): long while SAR below price (short while above)"),
}
PNAME = ["std", "fast", "slow"]

# ------------------------------------------------------------------ stop overlays
# (code, kind, a, b, text). kinds: 0 none, 1 fixed stop, 2 trailing %, 3 ATR trailing, 4 time stop, 5 take-profit+stop
STOPS = [
 ("none", 0, 0, 0, "no stop"),
 ("fix5", 1, .05, 0, "cut loss when close <= entry x 0.95"),
 ("fix10", 1, .10, 0, "cut loss when close <= entry x 0.90"),
 ("fix20", 1, .20, 0, "cut loss when close <= entry x 0.80"),
 ("trail10", 2, .10, 0, "trailing stop: exit when close <= highest close since entry x 0.90"),
 ("trail20", 2, .20, 0, "trailing stop: exit when close <= highest close since entry x 0.80"),
 ("atr2", 3, 2., 0, "ATR trailing stop: exit when close <= highest close since entry - 2 x ATR14"),
 ("atr3", 3, 3., 0, "ATR trailing stop: exit when close <= highest close since entry - 3 x ATR14"),
 ("atr4", 3, 4., 0, "ATR trailing stop: exit when close <= highest close since entry - 4 x ATR14"),
 ("time30", 4, 30, 0, "time stop: exit at the 30th bar after entry if close <= entry"),
 ("tp20sl10", 5, .20, .10, "take profit at close >= entry x 1.20, cut loss at close <= entry x 0.90"),
 ("tp50sl20", 5, .50, .20, "take profit at close >= entry x 1.50, cut loss at close <= entry x 0.80"),
]

@njit(cache=True)
def apply_stop(raw, C, A, kind, a, b):
    """Position = indicator state, except: after a stop (or take-profit) stay flat until the indicator has
    gone off and on again. Entry price = close of the signal bar."""
    T = len(C); out = np.zeros(T, dtype=np.int8); on = False; locked = False; ent = 0.0; hi = 0.0; n = 0
    for t in range(T):
        if raw[t] == 0:
            on = False; locked = False
        elif on:
            n += 1
            if C[t] > hi: hi = C[t]
            hit = False
            if kind == 1: hit = C[t] <= ent * (1 - a)
            elif kind == 2: hit = C[t] <= hi * (1 - a)
            elif kind == 3: hit = C[t] <= hi - a * A[t]
            elif kind == 4: hit = (n == int(a)) and C[t] <= ent
            elif kind == 5: hit = C[t] >= ent * (1 + a) or C[t] <= ent * (1 - b)
            if hit:
                on = False; locked = True
        elif not locked:
            on = True; ent = C[t]; hi = C[t]; n = 0
        out[t] = on
    return out

# ------------------------------------------------------------------ per-asset signal panels
OHLC = pd.read_pickle(f"{E.DATA}/ind/ohlc.pkl")

def panel(P, tf, name, pi, stop=None, tday=None):
    """Returns (Lpos, Spos) int8 (T,N) for indicator `name`, parameter index pi, computed on each asset's own bars.
    Only data up to the last row of P is used. stop = STOPS row -> Lpos is the stopped long machine."""
    H, Lw = OHLC[tf]["H"].reindex(P.index), OHLC[tf]["L"].reindex(P.index)
    fn, params, _ = IND[name]
    LP = np.zeros(P.shape, dtype=np.int8); SP = np.zeros(P.shape, dtype=np.int8)
    for j, c in enumerate(P.columns):
        ok = P[c].notna().values
        if tf == "d" and c in ("SPY", "GLD"):
            ok = ok & TDAY.reindex(P.index).values
        if ok.sum() < 5: continue
        Cc, Hc, Lc = P[c].values[ok].astype(float), H[c].values[ok].astype(float), Lw[c].values[ok].astype(float)
        l, s = fn(Hc, Lc, Cc, params[pi])
        if stop is not None and stop[1] != 0:
            l = apply_stop(l, Cc, atr(Hc, Lc, Cc, 14), stop[1], float(stop[2]), float(stop[3]))
        idx = np.maximum.accumulate(np.where(ok, np.arange(len(ok)), -1))  # ffill onto non-trading days
        cum = np.cumsum(ok) - 1
        v = cum >= 0
        LP[v, j] = l[cum[v]]; SP[v, j] = s[cum[v]]
        last = np.where(P[c].notna().values)[0][-1]   # delisted / after last print -> flat
        LP[last + 1:, j] = 0; SP[last + 1:, j] = 0
    return LP, SP

DD, D4 = E.load(), E.load_4h()
TDAY = DD["tday"]
def sub(D, cols):
    ix = [D["assets"].index(c) for c in cols]
    return dict(dates=D["dates"], assets=cols, P=D["P"][cols], R=D["R"][cols], tradable=np.ascontiguousarray(D["tradable"][:, ix]))

BOOKS = [  # (book name, tf, D, cols, bars_per_day, rebal)
 ("4h_BTC", "h4", ["BTC"]), ("4h_ETH", "h4", ["ETH"]), ("4h_SOL", "h4", ["SOL"]), ("4h_10coin", "h4", D4["assets"]),
 ("d_BTC", "d", ["BTC"]), ("d_ETH", "d", ["ETH"]), ("d_SPY", "d", ["SPY"]), ("d_GLD", "d", ["GLD"]), ("d_12asset", "d", DD["assets"]),
]
BD = {b: sub(D4 if tf == "h4" else DD, cols) for b, tf, cols in BOOKS}
FULL = {"h4": D4, "d": DD}

def run_book(book, tf, cols, W):
    """W: signed (T, Nfull) weights before 1/N. Returns daily rets (3, 6192) + meta."""
    D = BD[book]; full = FULL[tf]
    ix = [full["assets"].index(c) for c in cols]
    B = W[:, ix].astype(np.float64) / len(cols)
    if tf == "h4":
        r, meta = E.run_grid(D, B, levs=LEVS, rebals=["BAR"], bars_per_day=6)
        r = E.to_daily(r, D["dates"], DD["dates"])
    else:
        r, meta = E.run_grid(D, B, levs=LEVS, rebals=["D"])
    return r, meta

def main():
    t0 = time.time()
    # ---- mandatory look-ahead test: every indicator x 3 params x both timeframes, long & short, and every stop
    for tf in ("h4", "d"):
        D = FULL[tf]
        for name in IND:
            for pi in range(3):
                E.check_no_lookahead(lambda P: np.hstack(panel(P, tf, name, pi)), D)
                E.check_no_lookahead(lambda P: np.hstack(panel(P, tf, name, pi)), D, cut=int(len(D["P"]) * 0.6))
            for st in STOPS[1:]:
                E.check_no_lookahead(lambda P: panel(P, tf, name, 0, st)[0], D)
    print(f"look-ahead test passed: 17 indicators x 3 params x 2 timeframes x 2 cuts + 17 x 11 stops x 2 timeframes  ({time.time()-t0:.0f}s)")
    POS = {}  # (family, book, ind, pname, stop) -> not stored; positions saved per (tf, ind, pi, stop)
    fam = {k: ([], []) for k in ("INDLO", "INDLS", "INDSTOP")}
    for tf in ("h4", "d"):
        D = FULL[tf]
        for name, (fn, params, txt) in IND.items():
            for pi in range(3):
                LP, SP = panel(D["P"], tf, name, pi)
                POS[(tf, name, pi, "none")] = LP
                for b, btf, cols in BOOKS:
                    if btf != tf: continue
                    for famn, W in (("INDLO", LP), ("INDLS", LP.astype(np.int16) - SP)):
                        r, meta = run_book(b, tf, cols, W)
                        for k, m in enumerate(meta):
                            side = "long/flat" if famn == "INDLO" else "long/short"
                            fam[famn][0].append(r[k])
                            fam[famn][1].append(dict(book=b, tf=tf, ind=name, pset=PNAME[pi], param=str(params[pi]), stop="none", **m,
                                desc=f"{b} [{side}] {txt.format(params[pi])}; {'4h' if tf=='h4' else 'daily'} bars, 1/{len(cols)} per asset; {m['lev']}"))
            for st in STOPS:
                LP = POS[(tf, name, 0, "none")] if st[1] == 0 else panel(D["P"], tf, name, 0, st)[0]
                POS[(tf, name, 0, st[0])] = LP
                for b, btf, cols in BOOKS:
                    if btf != tf: continue
                    r, meta = run_book(b, tf, cols, LP)
                    for k, m in enumerate(meta):
                        fam["INDSTOP"][0].append(r[k])
                        fam["INDSTOP"][1].append(dict(book=b, tf=tf, ind=name, pset="std", param=str(params[0]), stop=st[0], **m,
                            desc=f"{b} [long/flat] {txt.format(params[0])} + {st[4]} (after a stop: flat until the indicator turns off and on again); {'4h' if tf=='h4' else 'daily'} bars, 1/{len(cols)} per asset; {m['lev']}"))
            print(tf, name, f"{time.time()-t0:.0f}s", flush=True)
    for k, (r, c) in fam.items():
        E.save_family(k, np.array(r, dtype=np.float32), pd.DataFrame(c))
    # buy & hold benchmark rows (same engine, same costs) + positions for trade statistics
    bh_r, bh_c = [], []
    for b, tf, cols in BOOKS:
        D = FULL[tf]
        W = D["P"].notna().values.astype(np.int8)
        r, meta = run_book(b, tf, cols, W)
        bh_r.append(r[0]); bh_c.append(dict(book=b))
    np.save(f"{E.DATA}/ind/bh_rets.npy", np.array(bh_r, dtype=np.float32))
    pd.to_pickle(POS, f"{E.DATA}/ind/pos.pkl")
    print("done", f"{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
