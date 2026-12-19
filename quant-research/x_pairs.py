"""Extension `pairs`: market-neutral pairs / stat-arb among the 10 large coins. Families PAIRZ, XSREV, BETAN.

Grid fixed before looking at any result (see GRID below). Every base signal row t uses closes up to and including bar t.
Usage: python x_pairs.py [fee]      fee omitted -> 0.001, families PAIRZ/XSREV/BETAN
                                    fee=0.0002  -> families L_PAIRZ/L_XSREV/L_BETAN (maker-level cost)
                                    fee=0       -> families Z_* (gross-of-fee diagnostic only)
Conventions fixed up front
* PAIRZ: pair (a,b); rolling OLS of log Pa on log Pb (with intercept) over W bars gives beta_t; z_t = residual_t / residual std of the
  same window (identical to (spread-mean)/std of spread = log Pa - beta_t log Pb over that window). Short the spread (short a / long b)
  when z > e, long when z < -e, no entry while |z| > 4; exit when z crosses 0; stop out when |z| > 4, then no re-entry until |z| < e.
  Legs are EQUAL NOTIONAL (+-half of the pair's gross), not beta-weighted. all45: 1/10 gross per active pair, total gross capped at 1.
  top5coint: on the first bar of each calendar month the 5 pairs with the lowest Dickey-Fuller t-statistic (no lags, OLS residual over
  the past 2W bars) become eligible until the next month start; 1/5 gross per active pair; a pair that loses eligibility is closed.
* XSREV: n-bar return, long the K worst / short the K best, equal weights, each leg 0.5 gross. Residual version ranks
  ret_n(i) - beta_i * ret_n(equal-weight market), beta_i = rolling beta of bar returns to the equal-weight market (60 bars daily, 180 bars 4h, 720 bars 1h).
* BETAN: long top K / short bottom K by L-bar return; leg notionals wL, wS (wL + wS = 1) chosen so wL*mean(beta longs) = wS*mean(beta shorts);
  beta = rolling beta of bar returns to BTC (60 bars daily, 180 bars 4h), clipped to [0.25, 4].
"""
import sys, time, itertools
import numpy as np, pandas as pd
from numba import njit
import engine

FEE = float(sys.argv[1]) if len(sys.argv) > 1 else 0.001
engine.FEE = FEE
PREFIX = "" if FEE == 0.001 else ("L_" if FEE == 0.0002 else "Z_")
COINS = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]
LEVS = [("fix", 1, 1), ("fix", 2, 2), ("fix", 3, 3), ("vt", 0.1, 3), ("vt", 0.2, 3), ("vt", 0.4, 3)]
TF = {"1d": dict(rebals=["D", "W0", "W3"], bpd=1, bw=60), "4h": dict(rebals=engine.REBALS_4H, bpd=6, bw=180),
      "1h": dict(rebals=["BAR", "D"], bpd=24, bw=720)}
# GRID
PAIR_W, PAIR_E, PAIR_PORT, PAIR_TF = (60, 120), (1.5, 2.5), ("all45", "top5coint"), ("1d", "4h")
REV_N, REV_K, REV_RES, REV_TF = (1, 3, 6), (1, 2, 3), (False, True), ("1d", "4h", "1h")
BN_L, BN_K = {"1d": (20, 60, 120), "4h": (42, 180)}, (2, 3)
STOP = 4.0


def load_tf(tf):
    if tf == "1d":
        return engine.load(universe=COINS)
    if tf == "4h":
        return engine.load_4h(universe=COINS)
    H = pd.read_pickle(f"{engine.DATA}/h1/panel_h1.pkl")
    R = H.pct_change(fill_method=None).fillna(0.0)
    return dict(dates=H.index, assets=list(H.columns), P=H, R=R, tradable=np.ones(H.shape, dtype=np.bool_))


# ---------------------------------------------------------------- PAIRZ
def pair_list(n):
    return list(itertools.combinations(range(n), 2))


def pair_z(P, W):
    """(T, n_pairs) z-score of the rolling-OLS residual."""
    L = np.log(P)
    cols = list(L.columns)
    m = L.rolling(W, min_periods=W).mean()
    v = (L * L).rolling(W, min_periods=W).mean() - m * m
    Z = np.full((len(L), len(pair_list(len(cols)))), np.nan)
    for k, (i, j) in enumerate(pair_list(len(cols))):
        a, b = L[cols[i]], L[cols[j]]
        cov = (a * b).rolling(W, min_periods=W).mean() - m[cols[i]] * m[cols[j]]
        beta = cov / v[cols[j]]
        res = (a - m[cols[i]]) - beta * (b - m[cols[j]])
        rv = v[cols[i]] - beta * beta * v[cols[j]]
        Z[:, k] = (res / np.sqrt(rv.where(rv > 1e-12))).values
    return Z


def pair_elig(P, W, top=5):
    """(T, n_pairs) bool: eligible set chosen on the first bar of each month from the past 2W bars (inclusive)."""
    L = np.log(P).values
    idx = P.index
    T, n = L.shape
    pairs = pair_list(n)
    ms = np.zeros(T, dtype=bool)
    ym = idx.year * 12 + idx.month
    ms[1:] = ym[1:] != ym[:-1]
    E = np.zeros((T, len(pairs)), dtype=bool)
    cur = np.zeros(len(pairs), dtype=bool)
    n2 = 2 * W
    for t in range(T):
        if ms[t]:
            cur = np.zeros(len(pairs), dtype=bool)
            if t >= n2 - 1:
                X = L[t - n2 + 1:t + 1]
                ok = ~np.isnan(X).any(0)
                ts = np.full(len(pairs), np.inf)
                for k, (i, j) in enumerate(pairs):
                    if ok[i] and ok[j]:
                        a, b = X[:, i], X[:, j]
                        bc = b - b.mean()
                        vb = (bc * bc).sum()
                        if vb <= 0:
                            continue
                        beta = (bc * (a - a.mean())).sum() / vb
                        s = (a - a.mean()) - beta * bc
                        x, dy = s[:-1], np.diff(s)
                        xc = x - x.mean()
                        sxx = (xc * xc).sum()
                        if sxx <= 0:
                            continue
                        g = (xc * (dy - dy.mean())).sum() / sxx
                        r = (dy - dy.mean()) - g * xc
                        se = np.sqrt((r * r).sum() / (len(x) - 2) / sxx)
                        if se > 0:
                            ts[k] = g / se
                o = np.argsort(ts, kind="stable")[:top]
                cur[o[np.isfinite(ts[o])]] = True
        E[t] = cur
    return E


@njit(cache=True)
def _pair_state(Z, elig, e, stop):
    T, K = Z.shape
    S = np.zeros((T, K))
    for k in range(K):
        s = 0
        blocked = False
        for t in range(T):
            x = Z[t, k]
            if np.isnan(x) or not elig[t, k]:
                s = 0
                blocked = False
                continue
            if s == 0:
                if blocked and abs(x) < e:
                    blocked = False
                if not blocked:
                    if x > e and x <= stop:
                        s = -1
                    elif x < -e and x >= -stop:
                        s = 1
            else:
                if abs(x) > stop:
                    s = 0
                    blocked = True
                elif (s == -1 and x <= 0.0) or (s == 1 and x >= 0.0):
                    s = 0
            S[t, k] = s
    return S


def build_pairz(P, W, e, port):
    Z = pair_z(P, W)
    pairs = pair_list(P.shape[1])
    if port == "all45":
        elig, u = np.ones(Z.shape, dtype=np.bool_), 0.1
    else:
        elig, u = pair_elig(P, W), 0.2
    S = _pair_state(Z, elig, float(e), STOP)
    scale = u * np.minimum(1.0, 1.0 / np.maximum(np.abs(S).sum(1) * u, 1e-12))
    B = np.zeros(P.shape)
    for k, (i, j) in enumerate(pairs):
        B[:, i] += 0.5 * S[:, k] * scale
        B[:, j] -= 0.5 * S[:, k] * scale
    return B


# ---------------------------------------------------------------- XSREV / BETAN
@njit(cache=True)
def _ls(score, K, wl, ws):
    """Long the K highest scores (leg weight wl[t]), short the K lowest (ws[t]). NaN score = not available."""
    T, N = score.shape
    B = np.zeros((T, N))
    for t in range(T):
        nv = 0
        for j in range(N):
            if not np.isnan(score[t, j]):
                nv += 1
        if nv < 2 * K or np.isnan(wl[t]) or np.isnan(ws[t]):
            continue
        x = np.where(np.isnan(score[t]), -np.inf, score[t])
        o = np.argsort(x, kind="mergesort")
        for i in range(K):
            B[t, o[N - 1 - i]] = wl[t] / K
            B[t, o[N - nv + i]] = -ws[t] / K
    return B


def roll_beta(r, x, w):
    """rolling beta of each column of r (NaN when unavailable) to series x."""
    mx = x.rolling(w, min_periods=w).mean()
    vx = (x * x).rolling(w, min_periods=w).mean() - mx * mx
    out = {}
    for c in r:
        cov = (r[c] * x).rolling(w, min_periods=w).mean() - r[c].rolling(w, min_periods=w).mean() * mx
        out[c] = cov / vx.where(vx > 1e-14)
    return pd.DataFrame(out)


def build_xsrev(P, n, K, resid, bw):
    Rn = P / P.shift(n) - 1
    score = Rn
    if resid:
        r = P.pct_change(fill_method=None)
        mkt = r.mean(axis=1)                       # equal-weight market of the coins that have a return on that bar
        beta = roll_beta(r, mkt, bw)
        Mn = (1 + mkt.fillna(0)).rolling(n).apply(np.prod, raw=True) - 1 if n > 1 else mkt
        score = Rn - beta.mul(Mn, axis=0)
    half = np.full(len(P), 0.5)
    return _ls(-score.values.astype(np.float64), K, half, half)   # long the worst, short the best


def build_betan(P, L, K, bw):
    r = P.pct_change(fill_method=None)
    beta = roll_beta(r, r["BTC"], bw).clip(0.25, 4.0)
    score = (P / P.shift(L) - 1).where(beta.notna())
    sv = score.values.astype(np.float64)
    half = np.full(len(P), 0.5)
    B0 = _ls(sv, K, half, half)
    bv = np.nan_to_num(beta.values)
    bl = (np.where(B0 > 0, bv, 0).sum(1)) / K
    bs = (np.where(B0 < 0, bv, 0).sum(1)) / K
    tot = bl + bs
    wl = np.where(tot > 0, bs / np.where(tot > 0, tot, 1), np.nan)
    return _ls(sv, K, wl, 1 - wl)


# ---------------------------------------------------------------- runner
def run_family(name, specs, DS, daily_dates, check=True):
    """specs: list of (tf, params dict, build closure P->B, desc)."""
    rets, rows = [], []
    for tf, par, fn, desc in specs:
        D = DS[tf]
        if check:
            engine.check_no_lookahead(fn, D)
        B = fn(D["P"])
        t0 = time.time()
        r, meta = engine.run_grid(D, B, levs=LEVS, rebals=TF[tf]["rebals"], vol_win=30, bars_per_day=TF[tf]["bpd"])
        if tf != "1d":
            r = engine.to_daily(r, D["dates"], daily_dates)
        act = (np.abs(B).sum(1) > 0)
        live = D["P"].notna().any(axis=1).values
        for m in meta:
            rows.append(dict(tf=tf, **par, **m, base_gross=float(np.abs(B).sum(1)[live].mean()), frac_active=float(act[live].mean()),
                             base_turnover_per_bar=float(np.abs(np.diff(B, axis=0)).sum(1)[live[1:]].mean()),
                             desc=f"{desc} | {tf} bars | sample {m['rebal']} | {m['lev']} | fee {FEE:.4%}"))
        rets.append(r)
        print(f"  {name} {tf} {par} ({time.time() - t0:.1f}s)", flush=True)
    rets = np.concatenate(rets)
    engine.save_family(PREFIX + name, rets, pd.DataFrame(rows))


if __name__ == "__main__":
    DS = {tf: load_tf(tf) for tf in TF}
    daily_dates = engine.load()["dates"]
    chk = PREFIX == ""
    sp = []
    for tf in PAIR_TF:
        for W in PAIR_W:
            for e in PAIR_E:
                for port in PAIR_PORT:
                    sp.append((tf, dict(W=W, e=e, port=port), (lambda P, W=W, e=e, port=port: build_pairz(P, W, e, port)),
                               f"PAIRZ {port}: rolling-OLS z over {W} bars, enter |z|>{e}, exit z=0, stop |z|>4, equal-notional legs"))
    run_family("PAIRZ", sp, DS, daily_dates, chk)
    sp = []
    for tf in REV_TF:
        for n in REV_N:
            for K in REV_K:
                for res in REV_RES:
                    bw = TF[tf]["bw"]
                    sp.append((tf, dict(n=n, K=K, resid=res), (lambda P, n=n, K=K, res=res, bw=bw: build_xsrev(P, n, K, res, bw)),
                               f"XSREV {'residual (beta to EW market, ' + str(bw) + ' bars)' if res else 'raw'}: long {K} worst / short {K} best by {n}-bar return among {len(DS[tf]['assets'])} coins"))
    run_family("XSREV", sp, DS, daily_dates, chk)
    sp = []
    for tf in BN_L:
        for L in BN_L[tf]:
            for K in BN_K:
                bw = TF[tf]["bw"]
                sp.append((tf, dict(L=L, K=K), (lambda P, L=L, K=K, bw=bw: build_betan(P, L, K, bw)),
                           f"BETAN: long top {K} / short bottom {K} by {L}-bar return, legs sized to equal beta to BTC ({bw}-bar)"))
    run_family("BETAN", sp, DS, daily_dates, chk)
    print("look-ahead checks passed for every base signal" if chk else "done", flush=True)
