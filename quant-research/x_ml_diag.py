"""Diagnostics for MLSEL: out-of-sample IC, hit rates, no-second-layer portfolios, feature importance."""
import numpy as np, pandas as pd
from scipy.stats import spearmanr
import engine as E, x_ml as M

pd.set_option("display.width", 260); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 60)
D = E.load(); dates = D["dates"]; P = D["P"]; V = P.values; T, N = V.shape
feat = M.features(P)
yr = np.repeat(dates.year.values[:, None], N, 1)
Y = {h: M.targets(P, h, feat[3])[0] for h in M.HORIZONS}

# (i) information coefficient + hit rate of the top-|prediction| asset
rows = []
for spec in M.SPECS:
    pred = np.load(f"{M.PRED_DIR}/pred_{M.spec_name(spec)}.npy")
    y = Y[spec[1]]
    ok = np.isfinite(pred) & np.isfinite(y)
    r = dict(model=spec[0], h=spec[1], target=spec[2], window=spec[3], n=int(ok.sum()),
             ic_pooled=spearmanr(pred[ok], y[ok])[0])
    # mean daily cross-sectional IC (does it rank assets on the same day?)
    cs = [spearmanr(pred[t][ok[t]], y[t][ok[t]])[0] for t in range(T) if ok[t].sum() >= 5]
    r["ic_xs_mean"] = np.nanmean(cs); r["ic_xs_t"] = np.nanmean(cs) / np.nanstd(cs) * np.sqrt(len(cs) / max(spec[1], 1))
    for yy in range(2019, 2027):
        k = ok & (yr == yy)
        r[f"ic{yy}"] = spearmanr(pred[k], y[k])[0] if k.sum() > 50 else np.nan
    # top-|pred| asset: is the predicted sign right?
    pa = np.where(ok, np.abs(pred), -1)
    j = pa.argmax(1); tt = np.nonzero(ok.any(1))[0]
    ps = np.sign(pred[tt, j[tt]]); ys = np.sign(y[tt, j[tt]])
    nz = ys != 0
    r["hit_top1"] = (ps[nz] == ys[nz]).mean(); r["top1_long_share"] = (ps > 0).mean()
    r["top1_mean_signed_fwd"] = np.mean(ps * y[tt, j[tt]])
    allnz = ok & (y != 0)
    r["hit_all"] = (np.sign(pred[allnz]) == np.sign(y[allnz])).mean()
    r["base_up_rate"] = (y[allnz] > 0).mean()
    rows.append(r)
ic = pd.DataFrame(rows)
ic.to_csv("results_ml_ic.csv", index=False)
print("=== (i) OOS IC per prediction set ===")
print(ic.round(3).to_string(index=False))
print("\nmean by model x horizon:")
print(ic.groupby(["model", "h"])[["ic_pooled", "ic_xs_mean", "hit_top1", "hit_all", "base_up_rate", "top1_long_share"]].mean().round(3).to_string())

# (ii) no second layer: daily, fixed 1x, abs1 / abs3 / ls for every prediction set
X = np.load(f"{E.OUT}/MLSEL_rets.npy"); cfg = pd.read_csv(f"{E.OUT}/MLSEL_cfg.csv")
sel = cfg[(cfg.rebal == "D") & (cfg.lev_mode == "fix") & (cfg.lev_p == 1)]
rows = []
for i, c in sel.iterrows():
    r = dict(model=c.model, h=c.h, target=c.target, window=c.window, rule=c["rule"], gross=c.avg_gross)
    for nm, s in (("A", "2020-09-01"), ("B", "2022-01-01")):
        m = dates >= pd.Timestamp(s)
        st = E.stats(X[i][m].astype(float))
        r.update({f"cagr{nm}": st["cagr"], f"mdd{nm}": st["mdd"], f"sh{nm}": st["sharpe"]})
    rows.append(r)
ns = pd.DataFrame(rows)
ns.to_csv("results_ml_nosecondlayer.csv", index=False)
print("\n=== (ii) plain daily 1x portfolios, A = 2020-09..2026-12, B = 2022-01..2026-12 ===")
print(ns[ns["rule"].isin(["abs1", "abs3", "ls"])].round(3).to_string(index=False))
print("\nall 7 rules: distribution over the 54 prediction sets")
print(ns.groupby("rule")[["cagrA", "mddA", "shA", "cagrB", "mddB", "shB"]].agg(["median", "max"]).round(3).to_string())
print("share of 378 daily-1x base signals with positive CAGR  A:", (ns.cagrA > 0).mean().round(3), " B:", (ns.cagrB > 0).mean().round(3),
      "| max sharpe A", ns.shA.max().round(2), "B", ns.shB.max().round(2))
# benchmarks on the same windows
for nm, w in (("BTC buy&hold", {"BTC": 1}), ("SPY buy&hold", {"SPY": 1}), ("GLD buy&hold", {"GLD": 1}), ("equal-weight 12", None)):
    B = np.zeros((T, N))
    if w is None:
        al = P.notna().values; B = al / np.maximum(al.sum(1, keepdims=True), 1)
    else:
        B[:, D["assets"].index(list(w)[0])] = P[list(w)[0]].notna().values
    r, _ = E.run_grid(D, B, levs=[("fix", 1, 1)], rebals=["D"])
    out = []
    for s in ("2020-09-01", "2022-01-01"):
        st = E.stats(r[0][dates >= pd.Timestamp(s)].astype(float)); out.append(f"cagr {st['cagr']:.3f} mdd {st['mdd']:.3f} sh {st['sharpe']:.2f}")
    print(f"benchmark {nm}: A {out[0]} | B {out[1]}")

# (iii) feature importance (mean over the semi-annual fits; ridge: coefficient on standardised features, GB: share of gain)
names = feat[2]
imp = {}
for spec in M.SPECS:
    a = np.load(f"{M.PRED_DIR}/imp_{M.spec_name(spec)}.npy")
    if spec[0].startswith("ridge"):
        imp[M.spec_name(spec)] = a.mean(0)
    else:
        imp[M.spec_name(spec)] = (a / a.sum(1, keepdims=True)).mean(0)
imp = pd.DataFrame(imp, index=names)
imp.to_csv("results_ml_importance.csv")
gbc = [c for c in imp if c.startswith("gb")]
print("\n=== (iii) GB gain share, mean over all GB sets / by horizon ===")
t = pd.DataFrame({"all": imp[gbc].mean(1)} | {f"h{h}": imp[[c for c in gbc if f"_h{h}_" in c]].mean(1) for h in M.HORIZONS})
print(t.sort_values("all", ascending=False).round(3).to_string())
print("\nridge100 coefficients, volscaled target, expanding (mean over fits) and sign stability across fits")
for h in M.HORIZONS:
    a = np.load(f"{M.PRED_DIR}/imp_ridge100_h{h}_volscaled_exp.npy")
    s = pd.DataFrame({"coef": a.mean(0), "share_fits_same_sign": (np.sign(a) == np.sign(a.mean(0))).mean(0)}, index=names)
    print(f"h={h}\n", s.reindex(s.coef.abs().sort_values(ascending=False).index).head(10).round(3).to_string())
