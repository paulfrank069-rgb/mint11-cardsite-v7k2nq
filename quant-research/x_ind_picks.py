"""Which indicator / stop do the USABLE walk-forward selection rules actually pick? + rank stability inside the trend group."""
import numpy as np, pandas as pd
from scipy.stats import spearmanr
import engine as E, wf
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 230)
dates = E.load()["dates"]
X, CFG = wf.load_fams(["INDLO", "INDLS", "INDSTOP"])
allc = pd.concat([CFG[f] for f in X], ignore_index=True)
cache = {}
for sp, fl, sel in (("IND_ALL", list(X), "top10_dd20"), ("INDSTOP", ["INDSTOP"], "top50_dd20"), ("INDLO", ["INDLO"], "top50_dd15"), ("INDLS", ["INDLS"], "top10_dd35")):
    cc = pd.concat([CFG[f] for f in fl], ignore_index=True)
    rows = []
    for su in wf.SETUPS:
        r, pk = wf.walk(X, CFG, dates, fl, su, cache)[sel]
        for p in pk:
            if p["test_start"] >= "2020-09-01":
                for i in p["idx"]:
                    rows.append(dict(setup=su, test_start=p["test_start"], **cc.iloc[i][["family", "book", "ind", "pset", "stop", "lev"]].to_dict()))
        if su == "R3":
            last = pk[-1]; ev = wf.evaluate(r, pk, dates)
            print(f"\n=== {sp} / {sel} (R3): OOS cagr {ev['cagr']:.3f} mdd {ev['mdd']:.3f} sharpe {ev['sharpe']:.2f}; yearly:", {k: round(v, 2) for k, v in ev.items() if k.startswith('y2')})
            print(" most recent picks (test from", last["test_start"], "):")
            for i in last["idx"][:10]: print("   ", cc.desc[i])
    d = pd.DataFrame(rows)
    for c in ("family", "ind", "stop", "book", "lev", "pset"):
        print(f" pick share by {c}:", d[c].value_counts(normalize=True).round(2).head(8).to_dict())
    d["combo"] = d.ind + "+" + d.stop
    print(" top (indicator+stop) combos picked:", d.combo.value_counts(normalize=True).round(3).head(8).to_dict())

det = pd.read_csv("indicator_league_detail.csv")
LF = det[(det.side == "long/flat") & (det.pset == "std")]
p = LF.groupby(["ind", "window"]).sharpe.mean().unstack("window")
tr = [i for i in p.index if i not in ("RSIMR", "BBMR", "STOCH")]
top = p["2020-09..2026-12"].sort_values(ascending=False).index[:10]
for nm, ix in (("all 17", p.index), ("14 trend/momentum only (drop RSIMR, BBMR, STOCH)", tr), ("top-10 of the full-window league only", top)):
    r = spearmanr(p.loc[ix, "2020-09..2021-12"], p.loc[ix, "2022-01..2026-12"])
    print(f"rank corr early vs late, {nm}: rho = {r.correlation:+.2f} (p = {r.pvalue:.2f})")
# statistical resolution: standard error of a Sharpe difference between two indicators (same book), via daily return differences
Xl, Cl = X["INDLO"], CFG["INDLO"]
m = (dates >= "2020-09-01")
def row(ind, book): return Xl[((Cl.ind == ind) & (Cl.pset == "std") & (Cl.book == book) & (Cl.lev_mode == "fix")).values][0][m].astype(float)
rng = np.random.default_rng(0)
for a, b in (("SMAX", "DON"), ("SMAX", "ST"), ("SMAX", "MACD"), ("SMAX", "RSIMR")):
    diffs = []
    books = sorted(Cl.book.unique())
    RA = np.array([row(a, bk) for bk in books]); RB = np.array([row(b, bk) for bk in books]); n = RA.shape[1]; blk = 60
    for _ in range(500):
        st = rng.integers(0, n - blk, n // blk); ix = (st[:, None] + np.arange(blk)).ravel()
        sa = (RA[:, ix].mean(1) / RA[:, ix].std(1)).mean() * np.sqrt(365); sb = (RB[:, ix].mean(1) / RB[:, ix].std(1)).mean() * np.sqrt(365)
        diffs.append(sa - sb)
    diffs = np.array(diffs)
    print(f"block-bootstrap mean-Sharpe difference {a} - {b}: {diffs.mean():+.2f}, 90% interval [{np.quantile(diffs, .05):+.2f}, {np.quantile(diffs, .95):+.2f}], P(diff<=0) = {(diffs <= 0).mean():.2f}")
