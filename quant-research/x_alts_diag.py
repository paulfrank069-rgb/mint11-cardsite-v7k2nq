"""Diagnostics for the alts extension: recent picks, ex-2021 performance, liquidity of holdings, cost sensitivity, benchmarks."""
import numpy as np, pandas as pd
import engine as E, wf
import x_alts as A
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 220)
dates = E.load()["dates"]
X, CFG = wf.load_fams(["ALTMOM", "ALTLS", "ALTTREND"])
D = A.load(); P = D["P"]; pp = A.prep(P); S = A.specs()
pos = dates.get_indexer(D["dates"])

def sub(r, a, b=None):
    m = (dates >= a) & ((dates <= b) if b is not None else True)
    return E.stats(r[m])

def spec_of(fam, i):
    return S[fam][i // 42]

def liq(fam, i, start="2020-09-01"):
    s = spec_of(fam, i); B = pd.DataFrame(A.build(P, s, pp), index=P.index, columns=P.columns)
    m = B.index >= start
    held = (B[m] != 0)
    mv = pp["mv"][m].where(held).stack()
    w = B[m].abs().where(held).stack()
    o = np.argsort(mv.values); cw = np.cumsum(w.values[o]) / w.sum()
    wq = lambda q: mv.values[o][np.searchsorted(cw, q)]
    return dict(median_usd_day=mv.median(), wmedian=wq(0.5), p10=mv.quantile(0.1), min=mv.min(), avg_names=held.sum(1).mean())

print("=== benchmarks (2020-09-01..end): BTC b&h, equal-weight top20/top100 daily rebalanced (gross, no costs)")
m = P.index >= "2020-09-01"
print("BTC", E.stats(D["R"]["BTC"][m].values))
for N in (20, 100):
    W = (pp["vrank"] <= N).astype(float); W = W.div(W.sum(1).clip(lower=1), axis=0)
    print("EW top", N, E.stats((W.shift(1) * D["R"]).sum(1)[m].values))

for sp, sel in [("ALTTREND", "cagr_dd50"), ("ALTTREND", "cagr_dd35"), ("ALTTREND", "top10_dd25"), ("ALT_ALL", "top10_dd35"), ("ALT_ALL", "top10_dd25")]:
    fl = ["ALTMOM", "ALTLS", "ALTTREND"] if sp == "ALT_ALL" else [sp]
    cfg = pd.concat([CFG[f] for f in fl], ignore_index=True)
    offs = np.cumsum([0] + [X[f].shape[0] for f in fl])
    print(f"\n=== {sp} / {sel}")
    for su in wf.SETUPS:
        r, pk = wf.walk(X, CFG, dates, fl, su, {})[sel]
        full = sub(r, pd.Timestamp("2020-09-01")); ex21 = sub(r, pd.Timestamp("2022-01-01")); l3 = sub(r, pd.Timestamp("2023-12-18"))
        print(f"{su}: OOS cagr {full['cagr']:.3f} mdd {full['mdd']:.3f} | from 2022-01-01 cagr {ex21['cagr']:.3f} mdd {ex21['mdd']:.3f} | last 3y cagr {l3['cagr']:.3f} mdd {l3['mdd']:.3f}")
        print("   window returns:", " ".join(f"{p['test_start'][:7]}:{p['oos_ret']:+.2f}" for p in pk if p["test_start"] >= "2020-09"))
        last = pk[-1]
        for i in last["idx"][:3]:
            fi = np.searchsorted(offs, i, side="right") - 1
            print("   latest pick:", cfg.desc[i], "| holdings liquidity (OOS):", {k: float(f"{v:.3g}") for k, v in liq(fl[fi], i - offs[fi]).items()})

print("\n=== hindsight-best configs: liquidity of holdings")
a = dates.get_loc(wf.COMMON_START)
for f in X:
    cg, md, sh = wf.train_metrics(X[f], a, len(dates)); i = int(np.argmax(np.where(md <= 0.5, cg, -9)))
    print(f, round(float(cg[i]), 3), CFG[f].desc[i], {k: float(f"{v:.3g}") for k, v in liq(f, i).items()})

print("\n=== cost sensitivity (fee per trade 0.1% -> 0.3% -> 0.5%), OOS 2020-09..end, fixed config = most recent R3 pick of ALTTREND/cagr_dd50 and hindsight bests")
r, pk = wf.walk(X, CFG, dates, ["ALTTREND"], "R3", {})["cagr_dd50"]
todo = [("ALTTREND", pk[-1]["idx"][0])]
for f in X:
    cg, md, sh = wf.train_metrics(X[f], a, len(dates)); todo.append((f, int(np.argmax(np.where(md <= 0.5, cg, -9)))))
m = P.index >= "2020-09-01"
for f, i in todo:
    row = CFG[f].iloc[i]; B = A.build(P, spec_of(f, i), pp); out = []
    for fee in (0.001, 0.003, 0.005):
        E.FEE = fee
        rr, meta = E.run_grid(D, B, levs=[(row.lev_mode, row.lev_p, row.lev_cap)], rebals=[row.rebal])
        st = E.stats(rr[0][m]); out.append(f"fee {fee:.1%}: cagr {st['cagr']:.3f} mdd {st['mdd']:.3f}")
    E.FEE = 0.001
    print(row.desc, "->", " | ".join(out))
