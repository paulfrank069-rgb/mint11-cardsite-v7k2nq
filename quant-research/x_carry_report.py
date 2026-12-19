import numpy as np, pandas as pd, engine as E, wf, x_carry as XC
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); pd.set_option("display.max_colwidth", 220)
d = pd.read_pickle(f"{E.DATA}/carry/carry.pkl"); F = d["F"]
# 1) simple arithmetic: average annualised funding per coin per year (sum of daily funding / days * 365)
tab = (F.groupby(F.index.year).mean() * 365 * 100).loc[2020:2026]
tab["MEAN10"] = tab.mean(1)
print("avg annualised funding % (short-perp receives), per coin per year (2026 = Jan-Nov):"); print(tab.round(1).to_string())
print("full-period mean %:", (F.mean() * 365 * 100).round(1).to_dict(), "all:", round(F.mean().mean() * 36500, 1))
print("share of days with negative daily funding:", (F < 0).sum().sum() / F.notna().sum().sum())
# 2) results by year
res = pd.read_csv("results_carry.csv")
yc = [c for c in res.columns if c.startswith("y")]
for sp, se in [("FUNDDIR", "top10_dd20"), ("CARRY_ALL", "top10_dd20"), ("FUNDDIR", "cagr_dd20"), ("CARRY", "top10_dd10"), ("CARRY", "cagr_dd50"), ("CARRY", "sharpe")]:
    print(sp, se); print(res[(res.space == sp) & (res.selector == se)][["setup", "cagr", "mdd", "mdd_fullspan", "sharpe", "win_pos", "ex_best", "usable"] + yc].round(3).to_string(index=False))
# 3) picks
dates = E.load()["dates"]
X, CFG = wf.load_fams(["CARRY", "FUNDDIR"])
for fam, se in [("FUNDDIR", "top10_dd20"), ("CARRY", "top10_dd10"), ("CARRY", "sharpe"), ("CARRY", "cagr_dd50")]:
    for su in ["R3", "EXP"]:
        r, pk = wf.walk(X, CFG, dates, [fam], su, {})[se]
        print(fam, se, su, "window oos:", [round(p["oos_ret"], 3) for p in pk if p["test_start"] >= "2020-09-01"])
        print("  last pick:", pk[-1]["test_start"], [CFG[fam].desc[i] for i in pk[-1]["idx"]][:10])
# 4) hindsight: CARRY full period, best by lev
a = dates.get_loc(wf.COMMON_START)
cg, md, sh = wf.train_metrics(X["CARRY"], a, len(dates))
c = CFG["CARRY"].assign(cagr=cg, mdd=md, sharpe=sh)
print(c.groupby("lev")[["cagr", "mdd", "sharpe", "avg_gross"]].agg(["max", "median"]).round(3))
print(c.sort_values("cagr", ascending=False).head(5)[["desc", "cagr", "mdd", "sharpe", "avg_gross", "frac_active"]].round(3).to_string(index=False))
print(c[(c.rebal == "W0") & (c.sel == "all") & (c.thr == 0) & (c.F == 7)][["lev", "cagr", "mdd", "sharpe", "avg_gross"]].round(3).to_string(index=False))
# 5) sanity/sensitivity outside the engine: daily-rebalanced 'all coins, 7d funding>0' carry, no borrow charge, 0.1% fee on turnover
Xp, Dc, D0 = XC.panels()
B = XC.build_carry(Xp, 7, "all", 0.0)
W = pd.DataFrame(B, index=dates).shift(2).fillna(0).values   # same 2-bar lag as the engine
gross_ret = (W * Dc["R"].values).sum(1)
turn = np.abs(np.diff(W, axis=0, prepend=0)).sum(1)
for L in (1, 2, 3):   # L = gross; L/2 per leg
    r = L * (gross_ret - turn * E.FEE)
    s = E.stats(r[a:])
    print(f"no-borrow sensitivity, gross {L}x ({L/2:g}x per leg): cagr {s['cagr']:.3f} mdd {s['mdd']:.3f} sharpe {s['sharpe']:.2f}")
y = pd.Series(2 * gross_ret, index=dates)[a:]
print("fully-invested (1x spot, 1x short perp), before fees/borrow, by year:", (y.add(1).groupby(y.index.year).prod() - 1).round(3).to_dict())
# 6) FUNDDIR control: is funding adding anything over plain beta/trend? compare base signals at 1x daily
cg, md, sh = wf.train_metrics(X["FUNDDIR"], a, len(dates))
c = CFG["FUNDDIR"].assign(cagr=cg, mdd=md, sharpe=sh)
print(c[(c.rebal == "D") & (c.lev == "fixed 1x")].pivot_table(index=["uni", "filt", "F"], columns="side", values=["cagr", "mdd", "sharpe"]).round(2).to_string())
P = D0["P"]
for name, Bc in [("BTC hold", np.eye(10)[0] * np.ones((len(P), 1))), ("ALL10 1/N hold", np.isfinite(P.values) / 10.0),
                 ("BTC > SMA100", np.eye(10)[0] * (P > P.rolling(100).mean()).values), ("ALL10 > SMA100", (P > P.rolling(100).mean()).values / 10.0)]:
    r, m = E.run_grid(D0, Bc, levs=[("fix", 1, 1)], rebals=["D"])
    s = E.stats(r[0][a:]); print("control", name, {k: round(v, 3) for k, v in s.items()})
