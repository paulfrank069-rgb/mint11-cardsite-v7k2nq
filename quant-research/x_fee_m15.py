"""Step 2: ONE pre-declared 15-minute family "M15" on BTC ETH SOL spot, run at 0.00% and 0.02% fee only.
Base signal row t uses 15m closes up to and including bar t; engine fills at the NEXT 15m close.
(a) momentum: sign of the last n-bar return, n in {4,16,48,96}; LO / LS
(b) reversal: long after an n-bar return < -z sigma (sigma = std of n-bar returns over the trailing 672 bars = 7 days),
    LS also shorts after > +z sigma; exit after h bars or when z crosses 0; n in {1,4}, z in {2,3}, h in {4,16}
(c) hour-of-day seasonality: rank the 24 UTC hours by mean 15m return over the trailing 60 days (5760 bars), long the top q
    hours (LS: short the bottom q), q in {4,8}. Position for the bar that will actually be held (t+2) is known from the calendar.
Universes BTC, ETH, SOL, slots3 (each coin its own signal in a fixed 1/3 slot). 112 base signals x 2 schedules x 4 leverage = 896 configs.
Schedule "D": the engine's built-in daily mask for intraday bars is `hour == 20`, which on 15m bars would be FOUR sampling bars a
day; this script substitutes a true once-a-day mask (the 23:45 bar, which closes the UTC day) without editing engine.py."""
import sys
import numpy as np, pandas as pd
import engine, x_h1
from x_fee_lib import run_family_set

COINS = ["BTC", "ETH", "SOL"]
LEVS = [("fix", 1, 1), ("fix", 3, 3), ("vt", 0.4, 3), ("vt", 0.8, 3)]
REBALS = ["BAR", "D"]
UNIV = ["BTC", "ETH", "SOL", "slots3"]
MOM_N = (4, 16, 48, 96)
REV_N, REV_Z, REV_H = (1, 4), (2, 3), (4, 16)
SEAS_Q = (4, 8)
SIG_WIN = 672
SEAS_DAYS = 60
BPD = 96

_orig_mask = engine.rebal_mask


def _mask15(dates, code):
    if code == "D4H":
        return np.asarray((dates.hour == 23) & (dates.minute == 45))
    return _orig_mask(dates, code)


def load_m15():
    H = pd.read_pickle(f"{engine.DATA}/fee/panel_m15.pkl")[COINS]
    R = H.pct_change(fill_method=None).fillna(0.0)
    return dict(dates=H.index, assets=list(H.columns), P=H, R=R, tradable=np.ones(H.shape, dtype=np.bool_))


def pos_seas(P, q, ls):
    r = P.pct_change(fill_method=None)
    hr = P.index.hour.values
    w = SEAS_DAYS * BPD
    out = np.zeros(P.shape)
    hr2 = (P.index + pd.Timedelta(minutes=30)).hour.values      # hour-of-day of bar t+2 (calendar)
    for j, c in enumerate(P.columns):
        x = r[c]
        M = np.full((len(P), 24), np.nan)
        for h in range(24):
            M[:, h] = x.where(hr == h, 0.0).where(x.notna()).rolling(w, min_periods=w).sum().values
        ok = ~np.isnan(M).any(1)
        rank = np.argsort(np.argsort(np.where(ok[:, None], M, 0.0), axis=1, kind="stable"), axis=1, kind="stable")
        tr = rank[np.arange(len(P)), hr2]
        out[:, j] = np.where(ok, (tr >= 24 - q).astype(float) - ((tr < q).astype(float) if ls else 0.0), 0.0)
    return out


def pos_rev(P, n, z, h, ls):
    r = P / P.shift(n) - 1
    sig = r.rolling(SIG_WIN, min_periods=SIG_WIN).std()
    return x_h1._rev_state((r / sig.where(sig > 0)).values, float(z), int(h), bool(ls))


def specs():
    S = []
    for n in MOM_N:
        for ls in (False, True):
            for u in UNIV:
                S.append(dict(family="M15", rule="mom", n=n, z=np.nan, h=np.nan, q=np.nan, side="LS" if ls else "LO", univ=u,
                              base=f"15m momentum: sign of last {n}-bar ({n*15}min) return, {'long/short' if ls else 'long/flat'}, {u}"))
    for n in REV_N:
        for z in REV_Z:
            for h in REV_H:
                for ls in (False, True):
                    for u in UNIV:
                        S.append(dict(family="M15", rule="rev", n=n, z=z, h=h, q=np.nan, side="LS" if ls else "LO", univ=u,
                                      base=f"15m reversal: long after {n}-bar return < -{z} sigma (672-bar std)"
                                           + (f", short after > +{z} sigma" if ls else "") + f", exit after {h} bars or z crossing 0, {u}"))
    for q in SEAS_Q:
        for ls in (False, True):
            for u in UNIV:
                S.append(dict(family="M15", rule="seas", n=np.nan, z=np.nan, h=np.nan, q=q, side="LS" if ls else "LO", univ=u,
                              base=f"15m seasonality: long the top {q} UTC hours-of-day by trailing-60d mean return"
                                   + (f", short the bottom {q}" if ls else "") + f", {u}"))
    return S


def build(P, s):
    ls = s["side"] == "LS"
    if s["rule"] == "mom":
        r = P / P.shift(int(s["n"])) - 1
        pos = (r > 0).values.astype(float) - ((r < 0).values.astype(float) if ls else 0.0)
    elif s["rule"] == "rev":
        pos = pos_rev(P, int(s["n"]), s["z"], s["h"], ls)
    else:
        pos = pos_seas(P, int(s["q"]), ls)
    pos = np.where(P.notna().values, np.nan_to_num(pos), 0.0)
    B = np.zeros(pos.shape)
    if s["univ"] == "slots3":
        B[:] = pos / P.shape[1]
    else:
        j = list(P.columns).index(s["univ"])
        B[:, j] = pos[:, j]
    return B


if __name__ == "__main__":
    engine.rebal_mask = _mask15
    D = load_m15()
    S = specs()
    print("base signals", len(S), "configs", len(S) * len(LEVS) * len(REBALS))
    masks = {"BAR": _mask15(D["dates"], "BAR"), "D": _mask15(D["dates"], "D4H")}
    sched = {"BAR": "sampled every 15m bar, filled at next 15m close",
             "D": "sampled once a day at the 23:45 UTC bar close, filled at next 15m close"}
    run_family_set(D, S, build, ["F00", "F02"], LEVS, REBALS, BPD, 10, 0.25, masks, sched)
