"""Diagnostics for the `event` extension: perp-restricted listing rules, cost sensitivity, picks, traded-coin liquidity."""
import numpy as np, pandas as pd
import engine as E, wf
import x_alts as A, x_event as X, x_event_perp as XP
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 250); pd.set_option("display.max_rows", 400)
D = A.load(); P = D["P"]; pp = X.prep(P); S = X.specs()
dates = E.load()["dates"]; pos = dates.get_indexer(D["dates"])
pk = pd.read_pickle(f"{E.DATA}/event/perp.pkl"); D2 = dict(D); D2["R"] = D["R"] - pk["F"]
m22 = dates >= pd.Timestamp("2022-01-01")


def perp_fam(name, fee):
    old = E.FEE; E.FEE = fee
    sl = S["EVLIST"]; out = np.zeros((len(sl) * 6, len(dates)), dtype=np.float32); rows = []; c = 0
    for s in sl:
        r, meta = E.run_grid(D2, XP.build(P, s, pp, pk["ok"]), levs=X.LEVS6, rebals=["D"])
        out[c:c + 6, pos] = r; c += 6
        rows += [dict({k: v for k, v in s.items() if k != "desc"}, **m, desc=f"EVLISTP {s['desc']} | {m['lev']}") for m in meta]
    E.FEE = old; E.save_family(name, out, pd.DataFrame(rows))


def summarize(names, pooled, tag):
    Xr, CFG = wf.load_fams(names)
    spaces = {f: [f] for f in names}
    if pooled: spaces[pooled] = names
    cache, rows, picks = {}, [], {}
    for sp, fl in spaces.items():
        for su in wf.SETUPS:
            for s, (r, p) in wf.walk(Xr, CFG, dates, fl, su, cache).items():
                st22 = E.stats(r[m22])
                rows.append(dict(space=sp, selector=s, setup=su, **wf.evaluate(r, p, dates), cagr22=st22["cagr"], mdd22=st22["mdd"]))
                picks[(sp, s, su)] = (p, fl, r)
    res = pd.DataFrame(rows)
    g = res.groupby(["space", "selector"]).agg(usable_all3=("usable", "all"), min_cagr=("cagr", "min"), max_mdd=("mdd_fullspan", "max"), min_sharpe=("sharpe", "min"),
        min_winpos=("win_pos", "min"), min_cagr22=("cagr22", "min"), max_mdd22=("mdd22", "max")).reset_index().sort_values("min_cagr", ascending=False)
    g.insert(0, "tag", tag)
    return g, picks, Xr, CFG, res


out = []
# --- costs: whole grid re-simulated at 0.3% and 0.5% per trade, walk-forward re-run (selection sees the higher costs too)
for fee, tg in ((0.003, "c3"), (0.005, "c5")):
    for fam, (r, cfg) in X.run(D, pp, S, fee=fee).items():
        E.save_family(f"{fam}_{tg}", r, cfg)
    perp_fam(f"EVLISTP_{tg}", fee)
g1, picks, Xr, CFG, res1 = summarize(["EVLIST", "EVVOL", "EVCRASH", "EVHIGH"], "EV_ALL", "fee0.1%")
gp, picksp, Xp, CFGp, resp = summarize(["EVLISTP"], None, "fee0.1%")
g3, *_ = summarize([f"{f}_c3" for f in ["EVLIST", "EVVOL", "EVCRASH", "EVHIGH"]], "EV_ALL", "fee0.3%")
g5, *_ = summarize([f"{f}_c5" for f in ["EVLIST", "EVVOL", "EVCRASH", "EVHIGH"]], "EV_ALL", "fee0.5%")
gp3, *_ = summarize(["EVLISTP_c3"], None, "fee0.3%"); gp5, *_ = summarize(["EVLISTP_c5"], None, "fee0.5%")
allg = pd.concat([g1, g3, g5, gp, gp3, gp5]); allg.to_csv("results_event_costs.csv", index=False)
print("\n=== usable rules by cost level (spot-style simulation) ===")
for g in (g1, g3, g5):
    print(g.tag.iloc[0], "usable:", int(g.usable_all3.sum())); print(g[g.usable_all3 | g.space.str.startswith("EVLIST") & g.selector.isin(["top50_dd35", "cagr_dd25", "top10_dd25"])].round(3).to_string(index=False))
print("\n=== EVLISTP: listing rules on the perp (only when perp exists; funding charged) ===")
for g in (gp, gp3, gp5):
    print(g.tag.iloc[0], "usable:", int(g.usable_all3.sum())); print(g.head(8).round(3).to_string(index=False))
print("\nper-year stitched OOS of the best usable rule EVLIST top50_dd35 / R3,R2,EXP:")
print(res1[(res1.space == "EVLIST") & (res1.selector == "top50_dd35")][["setup", "cagr", "mdd", "mdd_fullspan", "sharpe", "win_pos", "cagr22", "mdd22"] + [c for c in res1 if c.startswith("y2")]].round(3).to_string(index=False))
print("same selector on the perp-restricted family:")
print(resp[(resp.selector == "top50_dd35")][["setup", "cagr", "mdd", "mdd_fullspan", "sharpe", "win_pos", "cagr22", "mdd22"] + [c for c in resp if c.startswith("y2")]].round(3).to_string(index=False))
# hindsight for EVLISTP
a, b = dates.get_loc(wf.COMMON_START), len(dates)
cg, md, sh = wf.train_metrics(Xp["EVLISTP"], a, b); c = CFGp["EVLISTP"].copy(); c["cagr"] = cg; c["mdd"] = md; c["sharpe"] = sh
a2 = dates.get_loc(pd.Timestamp("2023-01-01")); cg, md, sh = wf.train_metrics(Xp["EVLISTP"], a2, b); c["cagr23"] = cg; c["mdd23"] = md; c["sharpe23"] = sh
print("\nEVLISTP hindsight (2020-09.. and 2023-01..), unlevered configs:")
print(c[c.lev == "fixed 1x"][["d", "h", "side", "S", "avg_gross", "cagr", "mdd", "sharpe", "cagr23", "mdd23", "sharpe23"]].round(3).to_string(index=False))
i = int(np.argmax(np.where(c.mdd <= 0.5, c.cagr, -9))); print("EVLISTP hindsight best dd<=50:", c.iloc[i][["cagr", "mdd", "sharpe"]].round(3).to_dict(), c.desc[i], "| n>=7.9:", int((c.cagr >= 7.9).sum()))

# --- most recent picks of the best usable rule
p, fl, r = picks[("EVLIST", "top50_dd35", "R3")]
last = p[-1]; print("\nmost recent window picks of EVLIST top50_dd35 (R3):", last["test_start"], last["test_end"], "n", len(last["idx"]), "oos_ret", round(last["oos_ret"], 3))
cc = CFG["EVLIST"].iloc[last["idx"]]; print(cc.groupby(["side", "d", "h"]).size().to_string()); print(cc.desc.head(6).to_string(index=False))
print("share of short configs among picks, per window:", [round(float((CFG["EVLIST"].iloc[q["idx"]].side < 0).mean()), 2) if q["idx"] else None for q in p])
print("avg gross of picks per window:", [round(float(CFG["EVLIST"].iloc[q["idx"]].avg_gross.mean()), 2) if q["idx"] else None for q in p])

# --- liquidity of the coins traded
mv = pp["mv"].values; Q = pp["Q"].values
def liq(s, label):
    B = X.build(P, s, pp); ent = (B != 0) & (np.vstack([np.zeros((1, B.shape[1])), B[:-1]]) == 0)
    q0 = Q[ent]; fut = pp["Q"].rolling(30, min_periods=5).median().shift(-30).values[ent]
    print(f"{label}: entries {ent.sum()}, median signal-day quote vol ${np.nanmedian(q0)/1e6:.1f}M, p10 ${np.nanpercentile(q0,10)/1e6:.1f}M; median trailing-30d-median vol ${np.nanmedian(mv[ent])/1e6:.1f}M (p10 ${np.nanpercentile(mv[ent][np.isfinite(mv[ent])],10)/1e6 if np.isfinite(mv[ent]).any() else float('nan'):.1f}M); median of next-30d median vol ${np.nanmedian(fut)/1e6:.1f}M")
liq(dict(fam="EVLIST", d=1, h=10, side=-1, S=10), "EVLIST short d1 h10 S10")
liq(dict(fam="EVLIST", d=7, h=3, side=-1, S=10), "EVLIST short d7 h3 S10")
liq(dict(fam="EVVOL", m=5, r=0.2, h=1, side=1, N=50, S=10), "EVVOL long top50 5x 20% h1")
liq(dict(fam="EVVOL", m=10, r=0.2, h=1, side=-1, N=200, S=10), "EVVOL fade top200 10x 20% h1")
liq(dict(fam="EVHIGH", n=365, h="sma", N=200, S=10, side=1), "EVHIGH top200 365d sma")
liq(dict(fam="EVCRASH", k=1, x=0.15, h=3, idio=1, N=50, S=10, side=1), "EVCRASH top50 1d<-15% idio h3")
# worst single days of an unlevered listing short
B = X.build(P, dict(fam="EVLIST", d=1, h=10, side=-1, S=10), pp); r, _ = E.run_grid(D, B, levs=[("fix", 1, 1)], rebals=["D"])
print("unlevered EVLIST short d1 h10 S10: worst 5 daily returns", np.sort(r[0])[:5].round(3), "| largest single-coin daily rise while short:", round(float((D["R"].values[2:] * (B[:-2] < 0)).max()), 2))
