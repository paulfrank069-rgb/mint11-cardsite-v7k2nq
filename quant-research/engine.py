"""Shared backtest engine. Every strategy family goes through `run_grid`, so costs,
borrow, execution lag and leverage rules are identical everywhere.

Conventions
-----------
* B[t]  = base signal weights (T x N, long-only, row sum <= 1), computed ONLY from closes <= t.
* Leverage layer scales B (fixed 1x/2x/3x, or volatility target with a leverage cap).
* Rebalance schedule: signal is sampled on rebalance days only.
* Next-bar execution: weights sampled at close t are traded at close t+1 and earn from t+2.
  SPY/GLD only trade on exchange days (trade is deferred to the next session).
* Costs: 0.10% of traded notional. Borrow: 6%/yr on gross exposure above 1x, accrued per bar.
* Positions drift between rebalances. Equity <= 0 is ruin (flat forever after).
"""
import os
import numpy as np, pandas as pd
from numba import njit, prange

DATA = os.environ.get("QDATA", "/tmp/claude-0/s/116613119492/scratchpad/data")
OUT = os.path.join(DATA, "out")
os.makedirs(OUT, exist_ok=True)
FEE = 0.001
BORROW = 0.06
ANN = 365.0

LEVS = [("fix", 1.0, 1.0), ("fix", 2.0, 2.0), ("fix", 3.0, 3.0)] + [
    ("vt", tgt, cap) for tgt in (0.1, 0.2, 0.4, 0.6, 0.8, 1.2) for cap in (1.0, 2.0, 3.0)]
REBALS = ["D", "W0", "W1", "W2", "W3", "W4", "ME"]  # daily, weekly Mon..Fri, month-end
REBALS_4H = ["BAR", "D"]  # every 4h bar, or once a day at 00:00 UTC


def load(universe=None):
    """Daily panel. Returns dict(dates, assets, P (T,N closes w/ NaN before listing), R, tday, tradable)."""
    d = pd.read_pickle(f"{DATA}/panel.pkl")
    cols = universe or (d["crypto"] + d["trad"])
    P = d["P"][cols]
    R = P.pct_change(fill_method=None).fillna(0.0)
    tradable = np.ones(P.shape, dtype=np.bool_)
    for j, c in enumerate(cols):
        if c in d["trad"]:
            tradable[:, j] = d["tday"].values
    return dict(dates=P.index, assets=list(cols), P=P, R=R, tday=d["tday"], tradable=tradable,
                crypto=[c for c in cols if c not in d["trad"]], trad=[c for c in cols if c in d["trad"]])


def load_4h(universe=None):
    d = pd.read_pickle(f"{DATA}/panel.pkl")
    H = d["H"][universe or d["crypto"]]
    R = H.pct_change(fill_method=None).fillna(0.0)
    return dict(dates=H.index, assets=list(H.columns), P=H, R=R, tradable=np.ones(H.shape, dtype=np.bool_))


def rebal_mask(dates, code):
    if code in ("D", "BAR"):
        return np.ones(len(dates), dtype=np.bool_)
    if code == "ME":
        return np.asarray(dates.is_month_end & (dates.hour == 0 if hasattr(dates, "hour") else True))
    if code == "D4H":  # 4h index: the bar that closes the UTC day (bar opening 20:00)
        return np.asarray(dates.hour == 20)
    return np.asarray(dates.dayofweek == int(code[1]))


@njit(cache=True)
def _sim(R, B, tradable, rb, mode, p1, cap, vol_win, ann, fee, borrow_bar):
    """One config. Returns (net bar returns, mean gross exposure)."""
    T, N = R.shape
    out = np.zeros(T)
    pos = np.zeros(N)          # weights as fraction of current equity
    tgt = np.zeros(N)          # last sampled (levered) target
    pending = np.zeros(N, dtype=np.bool_)
    have = False
    dead = False
    gsum = 0.0
    sampled_prev = False       # was bar t-1 a sampling bar?
    for t in range(T):
        if dead:
            continue
        # 1) mark to market
        pnl = 0.0
        gross = 0.0
        for j in range(N):
            pnl += pos[j] * R[t, j]
            gross += abs(pos[j])
        gsum += gross
        if gross > 1.0:
            pnl -= (gross - 1.0) * borrow_bar
        eq = 1.0 + pnl
        if eq <= 1e-6:
            out[t] = -1.0
            dead = True
            continue
        for j in range(N):
            pos[j] = pos[j] * (1.0 + R[t, j]) / eq
        # 2) execute the target sampled at the previous bar
        if sampled_prev:
            for j in range(N):
                pending[j] = True
        cost = 0.0
        if have:
            for j in range(N):
                if pending[j] and tradable[t, j]:
                    cost += abs(tgt[j] - pos[j]) * fee
                    pos[j] = tgt[j]
                    pending[j] = False
        out[t] = eq * (1.0 - cost) - 1.0
        # 3) sample a new target from information up to and including close t
        sampled_prev = rb[t]
        if rb[t]:
            g = 0.0
            for j in range(N):
                g += abs(B[t, j])   # gross exposure (shorts allowed in long/short families)
            scale = 0.0
            if g > 1e-12:
                if mode == 0:
                    scale = p1
                else:
                    if t >= vol_win:
                        m = 0.0
                        s2 = 0.0
                        for k in range(t - vol_win + 1, t + 1):
                            x = 0.0
                            for j in range(N):
                                x += B[t, j] * R[k, j]
                            m += x
                            s2 += x * x
                        m /= vol_win
                        var = s2 / vol_win - m * m
                        vol = np.sqrt(max(var, 0.0) * ann)
                        scale = p1 / vol if vol > 1e-9 else 0.0
                if scale * g > cap:
                    scale = cap / g
            for j in range(N):
                tgt[j] = B[t, j] * scale
            have = True
    return out, gsum / T


@njit(parallel=True, cache=True)
def _grid(R, B, tradable, rbs, modes, p1s, caps, vol_win, ann, fee, borrow_bar):
    C = len(modes) * rbs.shape[0]
    T = R.shape[0]
    out = np.zeros((C, T), dtype=np.float32)
    gr = np.zeros(C)
    nl = len(modes)
    for c in prange(C):
        i = c // nl
        k = c % nl
        r, g = _sim(R, B, tradable, rbs[i], modes[k], p1s[k], caps[k], vol_win, ann, fee, borrow_bar)
        out[c] = r.astype(np.float32)
        gr[c] = g
    return out, gr


def run_grid(D, B, levs=LEVS, rebals=REBALS, vol_win=30, bars_per_day=1):
    """Run every (rebalance x leverage) variant of base signal B.
    Returns (rets float32 (C,T) of NET bar returns, list of dict(rebal, lev, avg_gross))."""
    B = np.nan_to_num(np.asarray(B, dtype=np.float64))
    assert B.shape == D["R"].shape and (np.abs(B).sum(1) <= 1 + 1e-9).all()
    codes = ["D4H" if (bars_per_day > 1 and r == "D") else r for r in rebals]
    rbs = np.array([rebal_mask(D["dates"], r) for r in codes])
    modes = np.array([0 if l[0] == "fix" else 1 for l in levs])
    p1s = np.array([l[1] for l in levs])
    caps = np.array([l[2] for l in levs])
    out, gr = _grid(D["R"].values, B, D["tradable"], rbs, modes, p1s, caps, vol_win * bars_per_day,
                    ANN * bars_per_day, FEE, BORROW / ANN / bars_per_day)
    meta = []
    for i, r in enumerate(rebals):
        for k, l in enumerate(levs):
            meta.append(dict(rebal=r, lev=(f"fixed {l[1]:g}x" if l[0] == "fix" else f"voltarget {l[1]:.0%} cap {l[2]:g}x"),
                             lev_mode=l[0], lev_p=l[1], lev_cap=l[2], avg_gross=gr[i * len(levs) + k]))
    return out, meta


def to_daily(rets_bar, dates_bar, daily_dates):
    """Compound (C,Tbar) bar returns into (C,Tdaily) UTC-day returns on the common calendar."""
    day = dates_bar.normalize()
    codes, uniq = pd.factorize(day)
    lg = np.log1p(np.maximum(rets_bar.astype(np.float64), -0.999999))
    agg = np.zeros((rets_bar.shape[0], len(uniq)))
    np.add.at(agg.T, codes, lg.T)
    out = np.zeros((rets_bar.shape[0], len(daily_dates)), dtype=np.float32)
    pos = daily_dates.get_indexer(uniq)
    ok = pos >= 0
    out[:, pos[ok]] = np.expm1(agg[:, ok]).astype(np.float32)
    return out


def save_family(name, rets, cfg):
    """rets: (C,T) float32 daily net returns on the common daily calendar; cfg: DataFrame with C rows incl. 'desc'."""
    cfg = pd.DataFrame(cfg).reset_index(drop=True)
    assert rets.shape[0] == len(cfg) and "desc" in cfg
    np.save(f"{OUT}/{name}_rets.npy", np.ascontiguousarray(rets, dtype=np.float32))
    cfg.to_csv(f"{OUT}/{name}_cfg.csv", index=False)
    print(f"saved {name}: {rets.shape}")


def check_no_lookahead(build_fn, D, cut=None, tol=1e-9):
    """build_fn(P_dataframe) -> B (T,N). Recompute on truncated history; the past must not change."""
    P = D["P"]
    cut = cut or int(len(P) * 0.85)
    full = np.nan_to_num(np.asarray(build_fn(P)))[:cut]
    part = np.nan_to_num(np.asarray(build_fn(P.iloc[:cut])))
    d = np.abs(full - part).max()
    assert d < tol, f"LOOK-AHEAD: signal changes when future data is removed (max diff {d})"
    return True


def stats(r, dates=None):
    """r: 1-D daily net returns."""
    r = np.asarray(r, dtype=np.float64)
    eq = np.cumprod(1 + r)
    yrs = len(r) / ANN
    cagr = eq[-1] ** (1 / yrs) - 1 if eq[-1] > 0 else -1.0
    dd = 1 - eq / np.maximum.accumulate(np.maximum(eq, 1e-12))
    dd0 = max(dd.max(), 1 - eq.min()) if len(eq) else 0  # includes drawdown from the starting capital
    sh = r.mean() / r.std() * np.sqrt(ANN) if r.std() > 0 else 0.0
    out = dict(cagr=cagr, mdd=dd0, sharpe=sh, total=eq[-1] - 1)
    if dates is not None:
        m = pd.Series(r, index=dates).add(1).groupby([dates.year, dates.month]).prod() - 1
        out.update(avg_month=m.mean(), geo_month=(1 + cagr) ** (1 / 12) - 1, pos_months=(m > 0).mean())
    return out
