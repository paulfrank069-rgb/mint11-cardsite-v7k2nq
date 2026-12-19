"""Extra tables for the `lev` extension: hindsight ceiling per leverage variant, lowest-drawdown rules, recent picks."""
import numpy as np, pandas as pd
import engine as E, wf
from x_lev_wf import *
X, CFG = wf.load_fams(["LEVH4", "LEVLS"])
W = {f: np.load(f"{SP}/{f}_worst.npy") for f in X}
Xa = np.concatenate([X[f] for f in X]); Wa = np.concatenate([W[f] for f in X]); Ca = pd.concat([CFG[f] for f in X], ignore_index=True)
rows = []
for lev in Ca.lev.unique():
    for fam in ("LEVH4", "LEVLS"):
        m = ((Ca.lev == lev) & (Ca.family == fam)).values
        r = dict(lev=lev, fam=fam, avg_gross=Ca.avg_gross[m].mean())
        for nm, thr in (("close", None), ("ib80", -0.8)):
            c = fresh_ceiling(Xa, Wa, Ca, m, thr)
            Xs = Xa[m, A:]
            has = c["best_dd50"] > 0 and c["its_mdd"] <= 0.5
            r.update({f"{nm}_best_dd50": c["best_dd50"] if has else np.nan, f"{nm}_best_any": c["best_any"], f"{nm}_any_mdd": c["its_mdd_any"], f"{nm}_wiped": f"{c['n_wiped']}/{c['n']}"})
        rows.append(r)
t = pd.DataFrame(rows); t.to_csv("results_lev_bylev.csv", index=False); print(t.round(3).to_string(index=False))
for cap in (3, 5, 10, 20):
    m = (Ca.lev_cap <= cap).values
    for nm, thr in (("close", None), ("ib80", -0.8), ("ib50", -0.5)):
        c = fresh_ceiling(Xa, Wa, Ca, m, thr)
        eq_ok = c["its_mdd"] <= 0.5 and c["best_dd50"] > -1
        print(cap, nm, "dd50:", round(c["best_dd50"], 3) if eq_ok else None, round(c["its_mdd"], 3), "| any:", round(c["best_any"], 3), round(c["its_mdd_any"], 3), "wiped", c["n_wiped"], "/", c["n"])
# median config outcome per cap bucket (exact cap)
for cap in (3, 5, 10, 20):
    m = (Ca.lev_cap == cap).values
    eq = np.cumprod(1 + Xa[m, A:].astype(np.float64), 1)[:, -1]
    print("exact cap", cap, "n", m.sum(), "median total OOS return", round(np.median(eq) - 1, 3), "share ending below start", round((eq < 1).mean(), 3), "share wiped(close)", round((eq < 1e-3).mean(), 3))
spaces = {"LEVH4": ["LEVH4"], "LEVLS": ["LEVLS"], "LEV_ALL": ["LEVH4", "LEVLS"]}
g, P, S = walk_all(X, CFG, spaces)
print(g.sort_values("max_mdd").head(10).round(3).to_string(index=False))
print((g.min_cagr > 0).sum(), "of", len(g), "rules positive min_cagr;", (g.max_mdd <= 0.5).sum(), "with max_mdd<=0.5")
for su in wf.SETUPS:
    for pk in P[("LEVH4", "sharpe", su)][-3:]:
        print(su, pk["test_start"], round(pk["oos_ret"], 3), CFG["LEVH4"].desc[pk["idx"][0]])
res = pd.read_csv("results_lev.csv"); print(res[(res.space == "LEVH4") & (res.selector == "sharpe")][["setup", "cagr", "mdd", "mdd_fullspan", "sharpe", "win_pos", "ex_best"] + [c for c in res if c.startswith("y2")]].round(3).to_string(index=False))
