"""Extension h1: intraday 1-HOUR spot rules on BTC ETH SOL BNB XRP DOGE (USDT). Families H1MOM, H1REV, H1SEAS.

Base signal B (Tbar x 6, signed) uses 1h closes up to and including bar t. Engine: execution at the NEXT 1h close,
0.1% fee per traded notional, 6%/yr borrow above 1x gross, schedules BAR (sample every hour) and D (sample once a day;
engine hard-codes this to the bar opening 20:00 UTC when bars_per_day > 1).
"6-coin slots" = each coin runs its own signal in a fixed 1/6 slot (unlisted coin => that slot is cash).
Grid fixed before looking at any result. Usage: python x_h1.py [gross]   (gross = FEE 0 diagnostic, not saved as a family)
"""
import sys, time
import numpy as np, pandas as pd
from numba import njit
import engine

COINS = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE"]
LEVS = [("fix", 1, 1), ("fix", 2, 2), ("fix", 3, 3), ("vt", 0.4, 3), ("vt", 0.8, 3), ("vt", 1.2, 3)]
REBALS = ["BAR", "D"]
MOM_RULES = [("ret", n) for n in (6, 12, 24, 48, 96, 168)] + [("ma", n) for n in (24, 72, 168, 336)] + [("don", n) for n in (24, 72, 168)]
MOM_UNIV = ["BTC", "ETH", "SOL", "slots6"]
REV_N, REV_Z, REV_H = (1, 3, 6), (1.5, 2.5), (3, 12)
REV_UNIV = ["BTC", "ETH", "slots6"]
SEAS_Q = (4, 8)
SEAS_UNIV = ["BTC", "ETH", "slots6"]
SIG_WIN = 168          # bars for the rolling std of n-bar returns
SEAS_WIN = 90 * 24     # trailing 90 days


def load_h1():
    H = pd.read_pickle(f"{engine.DATA}/h1/panel_h1.pkl")[COINS]
    R = H.pct_change(fill_method=None).fillna(0.0)
    return dict(dates=H.index, assets=list(H.columns), P=H, R=R, tradable=np.ones(H.shape, dtype=np.bool_))


@njit(cache=True)
def _hyst(enter, exit_, valid):
    T, N = enter.shape
    on = np.zeros((T, N))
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
            on[t, j] = 1.0 if s else 0.0
    return on


@njit(cache=True)
def _rev_state(z, thr, h, ls):
    T, N = z.shape
    out = np.zeros((T, N))
    for j in range(N):
        s = 0
        age = 0
        for t in range(T):
            x = z[t, j]
            if np.isnan(x):
                s = 0
                continue
            if s == 1:
                age += 1
                if age >= h or x > 0:
                    s = 0
            elif s == -1:
                age += 1
                if age >= h or x < 0:
                    s = 0
            if s == 0:
                if x < -thr:
                    s = 1; age = 0
                elif ls and x > thr:
                    s = -1; age = 0
            out[t, j] = s
    return out


# ------------------------------------------------------------ per-coin positions in {-1,0,+1} (T x N)
def pos_mom(P, kind, n, ls):
    if kind == "ret":
        r = P / P.shift(n) - 1
        up, dn = (r > 0).values, (r < 0).values
    elif kind == "ma":
        s = P.rolling(n, min_periods=n).mean()
        up, dn = (P > s).values, (P < s).values
    else:  # donchian
        hi, lo = P.rolling(n, min_periods=n).max(), P.rolling(n, min_periods=n).min()
        hi2, lo2 = P.rolling(n // 2, min_periods=n // 2).max(), P.rolling(n // 2, min_periods=n // 2).min()
        valid = (hi.notna() & P.notna()).values
        lg = _hyst((P >= hi).values & valid, (P <= lo2).values, valid)
        if not ls:
            return lg
        return lg - _hyst((P <= lo).values & valid, (P >= hi2).values, valid)
    return up.astype(float) - (dn.astype(float) if ls else 0.0)


def pos_rev(P, n, z, h, ls):
    r = P / P.shift(n) - 1
    sig = r.rolling(SIG_WIN, min_periods=SIG_WIN).std()   # window ends at bar t (causal)
    zz = (r / sig.where(sig > 0)).values
    return _rev_state(zz, float(z), int(h), bool(ls))


def pos_seas(P, q, ls):
    """Bar t: rank hours-of-day by mean 1h return over bars (t-2160, t]. A target sampled at close t is filled at
    close t+1 and earns bar t+2, so the position is set by the hour-of-day of bar t+2 (calendar, known in advance)."""
    r = P.pct_change(fill_method=None)
    hr = P.index.hour.values
    out = np.zeros(P.shape)
    for j, c in enumerate(P.columns):
        x = r[c]
        M = np.full((len(P), 24), np.nan)
        for h in range(24):
            M[:, h] = x.where(hr == h, 0.0).where(x.notna()).rolling(SEAS_WIN, min_periods=SEAS_WIN).sum().values / 90.0
        ok = ~np.isnan(M).any(1)
        rank = np.argsort(np.argsort(np.where(ok[:, None], M, 0.0), axis=1, kind="stable"), axis=1, kind="stable")  # 0 = worst
        tr = rank[np.arange(len(P)), (hr + 2) % 24]
        out[:, j] = np.where(ok, (tr >= 24 - q).astype(float) - ((tr < q).astype(float) if ls else 0.0), 0.0)
    return out


def to_B(pos, cols, univ):
    B = np.zeros(pos.shape)
    if univ == "slots6":
        B[:] = pos / len(cols)
    else:
        j = list(cols).index(univ)
        B[:, j] = pos[:, j]
    return B


def specs():
    S = []
    for kind, n in MOM_RULES:
        for ls in (False, True):
            for u in MOM_UNIV:
                txt = {"ret": f"sign of {n}h return", "ma": f"close vs SMA({n}h)",
                       "don": f"Donchian: long at {n}h high, exit at {n//2}h low" + (f"; short at {n}h low, cover at {n//2}h high" if ls else "")}[kind]
                S.append(dict(family="H1MOM", rule=kind, n=n, z=np.nan, h=np.nan, q=np.nan, side="LS" if ls else "LO", univ=u,
                              base=f"1h {txt}, {'long/short' if ls else 'long/flat'}, {u}"))
    for n in REV_N:
        for z in REV_Z:
            for h in REV_H:
                for ls in (False, True):
                    for u in REV_UNIV:
                        S.append(dict(family="H1REV", rule="rev", n=n, z=z, h=h, q=np.nan, side="LS" if ls else "LO", univ=u,
                                      base=f"1h reversal: long after {n}h return < -{z} sigma (168h std of {n}h returns)"
                                           + (f", short after > +{z} sigma" if ls else "") + f", exit after {h}h or z crossing 0, {u}"))
    for q in SEAS_Q:
        for ls in (False, True):
            for u in SEAS_UNIV:
                S.append(dict(family="H1SEAS", rule="seas", n=np.nan, z=np.nan, h=np.nan, q=q, side="LS" if ls else "LO", univ=u,
                              base=f"1h seasonality: long the top {q} hours-of-day by trailing-90d mean return"
                                   + (f", short the bottom {q}" if ls else "") + f", {u}"))
    return S


def build(P, s):
    ls = s["side"] == "LS"
    if s["family"] == "H1MOM":
        pos = pos_mom(P, s["rule"], int(s["n"]), ls)
    elif s["family"] == "H1REV":
        pos = pos_rev(P, int(s["n"]), s["z"], s["h"], ls)
    else:
        pos = pos_seas(P, int(s["q"]), ls)
    pos = np.where(P.notna().values, np.nan_to_num(pos), 0.0)
    return to_B(pos, P.columns, s["univ"])


def trade_stats(B, P, mask, univ):
    """entries/yr = position openings or sign flips per year (summed over coins); turnover = round-trip notionals/yr at 1x."""
    cols = list(P.columns) if univ == "slots6" else [univ]
    first = min(P[c].first_valid_index() for c in cols)
    yrs = (P.index[-1] - first).days / 365.0
    Bs = B[mask]
    sg = np.sign(Bs)
    ent = ((sg[1:] != 0) & (sg[1:] != sg[:-1])).sum()
    return ent / yrs, np.abs(np.diff(Bs, axis=0)).sum() / 2 / yrs


if __name__ == "__main__":
    gross = len(sys.argv) > 1 and sys.argv[1] == "gross"
    if gross:
        engine.FEE = 0.0
    D = load_h1()
    daily = engine.load()["dates"]
    S = specs()
    print("base signals:", pd.Series([s["family"] for s in S]).value_counts().to_dict(), "FEE", engine.FEE)
    masks = {"BAR": engine.rebal_mask(D["dates"], "BAR"), "D": engine.rebal_mask(D["dates"], "D4H")}
    out = {f: ([], []) for f in ("H1MOM", "H1REV", "H1SEAS")}
    t0 = time.time()
    for i, s in enumerate(S):
        B = build(D["P"], s)
        if not gross:
            engine.check_no_lookahead(lambda P: build(P, s), D)
            engine.check_no_lookahead(lambda P: build(P, s), D, cut=int(len(D["P"]) * 0.5) + 7)
        rets, meta = engine.run_grid(D, B, levs=LEVS, rebals=REBALS, bars_per_day=24)
        out[s["family"]][0].append(engine.to_daily(rets, D["dates"], daily))
        for m in meta:
            e, to = trade_stats(B, D["P"], masks[m["rebal"]], s["univ"])
            sched = "sampled every 1h bar" if m["rebal"] == "BAR" else "sampled once a day at the close of the 20:00 UTC bar"
            out[s["family"]][1].append(dict(s, **m, entries_per_yr=e, turnover_rt_per_yr=to,
                                           desc=f"{s['base']} | {sched}, filled at next 1h close | {m['lev']}"))
        if i % 20 == 0:
            print(i, len(S), round(time.time() - t0), "s", flush=True)
    if not gross:
        print("look-ahead check passed for all", len(S), "base signals (2 cut points each)")
    for f, (r, c) in out.items():
        X = np.concatenate(r)
        if gross:
            np.save(f"{engine.DATA}/h1/{f}_gross_rets.npy", X)
        else:
            engine.save_family(f, X, pd.DataFrame(c).drop(columns=["base"]))
