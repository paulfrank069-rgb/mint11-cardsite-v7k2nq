"""Walk-forward selection over the precomputed config return matrices.

Three setups: rolling 3y train / 6m test (R3), rolling 2y / 6m (R2), expanding / 6m (EXP).
Test windows start every 1 Mar and 1 Sep. Parameters are chosen ONLY from the train window.
A "strategy" here = (family grid, selection rule). Its out-of-sample track record is the
stitched test windows.
"""
import json, os, sys
import numpy as np, pandas as pd
from numba import njit, prange
import engine as E

FAMS = ["ROT", "RP", "TREND", "TRENDPF", "MR", "H4TREND", "H4MR"]
COMMON_START = pd.Timestamp("2020-09-01")
SETUPS = {"R3": 3, "R2": 2, "EXP": None}
# round 1: dd50/35/25 + sharpe + calmar.  round 2 (added after round 1 showed train DD limits do not hold
# out of sample): tighter train-DD limits 20/15/10 and broader top-50 blends.
SELECTORS = ["sharpe", "calmar"] + [f"{k}_dd{d}" for d in (50, 35, 25, 20, 15, 10) for k in ("cagr", "top10", "top50")]


@njit(parallel=True, cache=True)
def train_metrics(X, a, b):
    """Per-row CAGR, maxDD (from start capital), Sharpe over columns [a,b)."""
    C = X.shape[0]
    n = b - a
    cagr = np.zeros(C); mdd = np.zeros(C); sh = np.zeros(C)
    for c in prange(C):
        eq = 1.0; peak = 1.0; d = 0.0; s = 0.0; s2 = 0.0
        for t in range(a, b):
            r = X[c, t]
            eq *= (1.0 + r)
            if eq > peak:
                peak = eq
            dd = 1.0 - eq / peak
            if dd > d:
                d = dd
            s += r; s2 += r * r
        m = s / n
        v = s2 / n - m * m
        cagr[c] = eq ** (365.0 / n) - 1.0 if eq > 0 else -1.0
        mdd[c] = d
        sh[c] = m / np.sqrt(v) * np.sqrt(365.0) if v > 1e-14 else 0.0
    return cagr, mdd, sh


@njit(parallel=True, cache=True)
def liquidate(X, thr):
    """Liquidation rule: the first daily loss worse than `thr` wipes the account (flat afterwards)."""
    n = 0
    for c in prange(X.shape[0]):
        for t in range(X.shape[1]):
            if X[c, t] <= thr:
                X[c, t] = -1.0
                X[c, t + 1:] = 0.0
                n += 1
                break
    return n


def windows(dates, setup):
    yrs = SETUPS[setup]
    first = pd.Timestamp("2020-09-01") if yrs == 3 else pd.Timestamp("2019-09-01")
    out = []
    ts = first
    while ts <= dates[-1]:
        te = min(ts + pd.DateOffset(months=6) - pd.Timedelta(days=1), dates[-1])
        tr0 = ts - pd.DateOffset(years=yrs) if yrs else dates[0]
        out.append((dates.get_loc(tr0), dates.get_loc(ts), dates.get_loc(te) + 1))
        ts = ts + pd.DateOffset(months=6)
    return out


def pick(sel, cagr, mdd, sh):
    """Return array of chosen config indices (1 or up to 10). Train data only."""
    if sel == "sharpe":
        return np.array([np.argmax(sh)])
    if sel == "calmar":
        return np.array([np.argmax(np.where(cagr > 0, cagr / np.maximum(mdd, 0.02), -1))])
    lim = int(sel[-2:]) / 100
    score = np.where((mdd <= lim) & (cagr > 0), cagr, -np.inf)
    if not np.isfinite(score).any():
        return np.array([], dtype=int)  # nothing qualifies -> cash
    if sel.startswith("top"):
        idx = np.argsort(-score)[:int(sel[3:5])]
        return idx[np.isfinite(score[idx])]
    return np.array([np.argmax(score)])


def load_fams(fams=FAMS):
    X, CFG = {}, {}
    for f in fams:
        p = f"{E.OUT}/{f}_rets.npy"
        if not os.path.exists(p):
            print("missing", f); continue
        X[f] = np.load(p)
        print(f, X[f].shape, "liquidated configs:", liquidate(X[f], -0.9))
        c = pd.read_csv(f"{E.OUT}/{f}_cfg.csv")
        c["family"] = f
        CFG[f] = c
    return X, CFG


def walk(X, CFG, dates, fams_for, setup, metric_cache):
    """fams_for: list of families pooled into one search space. Returns dict sel -> (oos returns Series, picks list)."""
    T = len(dates)
    res = {s: (np.zeros(T), []) for s in SELECTORS}
    prev = {s: None for s in SELECTORS}
    gross = np.concatenate([CFG[f]["avg_gross"].values for f in fams_for])
    offs = np.cumsum([0] + [X[f].shape[0] for f in fams_for])
    for (a, b, c) in windows(dates, setup):
        ms = []
        for f in fams_for:
            k = (f, a, b)
            if k not in metric_cache:
                metric_cache[k] = train_metrics(X[f], a, b)
            ms.append(metric_cache[k])
        cagr, mdd, sh = [np.concatenate([m[i] for m in ms]) for i in range(3)]
        for s in SELECTORS:
            idx = pick(s, cagr, mdd, sh)
            r = np.zeros(c - b)
            for i in idx:
                fi = np.searchsorted(offs, i, side="right") - 1
                r += X[fams_for[fi]][i - offs[fi], b:c].astype(np.float64) / len(idx)
            key = tuple(idx)
            if prev[s] is not None and key != prev[s]:  # cost of switching books at the window boundary
                g_old = gross[list(prev[s])].mean() if len(prev[s]) else 0
                g_new = gross[idx].mean() if len(idx) else 0
                r[0] = (1 + r[0]) * (1 - E.FEE * (g_old + g_new)) - 1
            prev[s] = key
            res[s][0][b:c] = r
            res[s][1].append(dict(train_start=str(dates[a].date()), test_start=str(dates[b].date()),
                                  test_end=str(dates[c - 1].date()), idx=[int(i) for i in idx],
                                  is_cagr=float(np.mean(cagr[idx])) if len(idx) else 0.0,
                                  is_mdd=float(np.mean(mdd[idx])) if len(idx) else 0.0,
                                  is_sharpe=float(np.mean(sh[idx])) if len(idx) else 0.0,
                                  oos_ret=float(np.prod(1 + r) - 1)))
    return res


def evaluate(r, picks, dates, start=COMMON_START):
    m = dates >= start
    st = E.stats(r[m], dates[m])
    w = np.array([p["oos_ret"] for p in picks if pd.Timestamp(p["test_start"]) >= start])
    full = E.stats(r[dates >= pd.Timestamp(picks[0]["test_start"])])
    st.update(n_win=len(w), win_pos=(w > 0).mean(), ex_best=np.prod(1 + np.delete(w, np.argmax(w))) - 1,
              mdd_fullspan=full["mdd"],
              is_cagr=np.mean([p["is_cagr"] for p in picks]), is_mdd=np.mean([p["is_mdd"] for p in picks]),
              is_sharpe=np.mean([p["is_sharpe"] for p in picks]))
    st["usable"] = bool(max(st["mdd"], st["mdd_fullspan"]) <= 0.5 and st["win_pos"] > 0.5 and st["ex_best"] > 0)
    y = pd.Series(r[m], index=dates[m]).add(1).groupby(dates[m].year).prod() - 1
    st.update({f"y{k}": v for k, v in y.items()})
    return st


def main():
    D = E.load()
    dates = D["dates"]
    X, CFG = load_fams()
    fams = list(X)
    spaces = {f: [f] for f in fams}
    spaces["ALL"] = fams
    cache, rows, series, allpicks = {}, [], {}, {}
    for name, fl in spaces.items():
        for setup in SETUPS:
            res = walk(X, CFG, dates, fl, setup, cache)
            for s, (r, picks) in res.items():
                series[(name, s, setup)] = r
                allpicks[(name, s, setup)] = picks
    # ensembles: equal blend (rebalanced daily) of the per-family picks under the same selection rule
    ens = {"ENS_ALL7": fams, "ENS_DAILY5": [f for f in fams if not f.startswith("H4")],
           "ENS_TREND3": [f for f in ["ROT", "TRENDPF", "H4TREND"] if f in fams]}
    for en, fl in ens.items():
        for setup in SETUPS:
            for s in SELECTORS:
                series[(en, s, setup)] = np.mean([series[(f, s, setup)] for f in fl], axis=0)
                pk = []
                for i, p0 in enumerate(allpicks[(fl[0], s, setup)]):
                    ps = [allpicks[(f, s, setup)][i] for f in fl]
                    a, b = dates.get_loc(p0["test_start"]), dates.get_loc(p0["test_end"]) + 1
                    pk.append(dict(p0, idx=[], is_cagr=np.mean([p["is_cagr"] for p in ps]),
                                   is_mdd=np.mean([p["is_mdd"] for p in ps]), is_sharpe=np.mean([p["is_sharpe"] for p in ps]),
                                   oos_ret=float(np.prod(1 + series[(en, s, setup)][a:b]) - 1)))
                allpicks[(en, s, setup)] = pk
    for (name, s, setup), r in series.items():
        rows.append(dict(space=name, selector=s, setup=setup, **evaluate(r, allpicks[(name, s, setup)], dates)))
    res = pd.DataFrame(rows)
    res.to_csv("results_all.csv", index=False)
    g = res.groupby(["space", "selector"])
    summ = g.agg(usable_all3=("usable", "all"), min_cagr=("cagr", "min"), mean_cagr=("cagr", "mean"),
                 max_mdd=("mdd", "max"), max_mdd_full=("mdd_fullspan", "max"), min_sharpe=("sharpe", "min"),
                 min_winpos=("win_pos", "min"), min_exbest=("ex_best", "min"), is_cagr=("is_cagr", "mean"),
                 is_mdd=("is_mdd", "mean")).reset_index().sort_values("min_cagr", ascending=False)
    summ.to_csv("results_summary.csv", index=False)
    pd.to_pickle(dict(series=series, picks=allpicks, dates=dates), f"{E.DATA}/wf_out.pkl")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
    print("n configs:", {f: X[f].shape[0] for f in fams}, "total", sum(X[f].shape[0] for f in fams))
    print("meta-strategies:", len(summ), " usable in all 3 setups:", int(summ.usable_all3.sum()))
    print(summ.round(3).to_string(index=False))


if __name__ == "__main__":
    main()


def run_spaces(names, out_csv=None, pooled=None):
    """Walk-forward + hindsight ceiling for the given saved families. Returns (summary, ceiling) DataFrames."""
    dates = E.load()["dates"]
    X, CFG = load_fams(names)
    a, b = dates.get_loc(COMMON_START), len(dates)
    ceil = []
    for f in X:
        cg, md, sh = train_metrics(X[f], a, b)
        ok = md <= 0.5
        i = int(np.argmax(np.where(ok, cg, -9))); j = int(np.argmax(cg))
        ceil.append(dict(family=f, n=len(cg), hindsight_best_cagr_dd50=cg[i], its_mdd=md[i], desc_dd50=CFG[f].desc[i],
                         hindsight_best_cagr_any=cg[j], its_mdd_any=md[j], n_ge_790pct=int((cg >= 7.9).sum()),
                         n_ge_790pct_dd50=int((ok & (cg >= 7.9)).sum()), max_sharpe=sh.max()))
    spaces = {f: [f] for f in X}
    if pooled:
        spaces[pooled] = list(X)
    cache, rows = {}, []
    for sp, fl in spaces.items():
        for su in SETUPS:
            for s, (r, pk) in walk(X, CFG, dates, fl, su, cache).items():
                rows.append(dict(space=sp, selector=s, setup=su, **evaluate(r, pk, dates)))
    res = pd.DataFrame(rows)
    if out_csv:
        res.to_csv(out_csv, index=False)
    g = res.groupby(["space", "selector"]).agg(usable_all3=("usable", "all"), min_cagr=("cagr", "min"), mean_cagr=("cagr", "mean"),
        max_mdd=("mdd_fullspan", "max"), min_sharpe=("sharpe", "min"), min_winpos=("win_pos", "min"), min_exbest=("ex_best", "min"),
        is_cagr=("is_cagr", "mean"), is_mdd=("is_mdd", "mean")).reset_index().sort_values("min_cagr", ascending=False)
    return g, pd.DataFrame(ceil)
