"""Event-study tables for the `event` extension: raw (not slot-limited) events, entry at next close (engine timing),
exit h bars later (last traded price if the coin stops trading), net of 2 x 0.1%."""
import numpy as np, pandas as pd
import engine as E, x_alts as A, x_event as X
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 500)
D = A.load(); P = D["P"]; pp = X.prep(P); C = (1 + D["R"]).cumprod()  # R is 0 across gaps (token swaps) and after delisting
yrs = P.index.year.values


def fwd(h, lag=1):
    r = (C.shift(-(h + lag)) / C.shift(-lag) - 1).where(P.shift(-lag).notna()).values
    return r


def study(ev, h, side=1, lag=1, cost=0.002):
    r = fwd(h, lag); ok = ev & np.isfinite(r)
    x = side * r[ok] - cost; y = np.repeat(yrs[:, None], ev.shape[1], 1)[ok]
    s = pd.Series(x).groupby(y)
    return s.mean(), s.count(), x, pd.Series(x).groupby(y).median()


rows = []
def add(fam, label, ev, h, side=1, lag=1):
    mean, cnt, x, med = study(ev, h, side, lag)
    if len(x) == 0: return
    d = dict(fam=fam, rule=label, h=h, n=len(x), mean=x.mean(), median=np.median(x), hit=(x > 0).mean(), t=x.mean() / x.std() * np.sqrt(len(x)) if len(x) > 2 else 0)
    for y in range(2018, 2027):
        d[f"m{y}"] = mean.get(y, np.nan); d[f"n{y}"] = cnt.get(y, 0)
    rows.append(d)

for d in (1, 3, 7):
    ev, _ = X.ev_list(P, pp, d)
    for h in (3, 10, 30):
        add("EVLIST", f"long listing, entry close day {2 if d == 1 else d}", ev, h)
ev, _ = X.ev_list(P, pp, 1)
for h in (3, 10, 30):
    add("EVLIST", "long listing, entry close day 1 (needs announcement; not in grid)", ev, h, lag=0)
for N in (50, 200):
    for m in (3, 5, 10):
        for r in (0.10, 0.20):
            ev, _ = X.ev_vol(P, pp, m, r, N)
            for h in (1, 3, 7):
                add("EVVOL", f"long top{N} vol>{m}x ret>{r:.0%}", ev, h)
    for k in (1, 3):
        for x in (0.15, 0.25, 0.35):
            for idio in (0, 1):
                ev, _ = X.ev_crash(P, pp, k, x, idio, N)
                for h in (1, 3, 7):
                    add("EVCRASH", f"long top{N} {k}d<-{x:.0%}{' idio' if idio else ''}", ev, h)
    for n in (90, 180, 365):
        ev, _ = X.ev_high(P, pp, n, N)
        for h in (5, 20, 60):
            add("EVHIGH", f"long top{N} new {n}d high", ev, h)
T = pd.DataFrame(rows); T.to_csv("results_event_study.csv", index=False)
mc = ["fam", "rule", "h", "n", "mean", "median", "hit", "t"] + [f"m{y}" for y in range(2018, 2027)]
print("MEAN NET RETURN PER EVENT (long side; short = -(mean+0.002)-0.002), by year"); print(T[mc].round(3).to_string(index=False))
print("\nEVENT COUNTS BY YEAR"); print(T[["fam", "rule", "h", "n"] + [f"n{y}" for y in range(2018, 2027)]][T.h.isin([3, 5])].to_string(index=False))
# market benchmark: mean h-day return of an average eligible top200 coin, for comparison
el = (pp["vrank"] <= 200).values
for h in (1, 3, 7, 20, 60):
    mean, cnt, x, _ = study(el, h, cost=0.0)
    print(f"baseline: any top200 coin-day, {h}d fwd mean {x.mean():.4f} median {np.median(x):.4f} | by year", mean.round(3).to_dict())
