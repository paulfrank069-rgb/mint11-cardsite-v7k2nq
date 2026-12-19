"""Walk-forward evaluation of the h1 families + cost-drag diagnostics (gross matrices come from `python x_h1.py gross`)."""
import numpy as np, pandas as pd
import engine as E, wf

pd.set_option("display.width", 320); pd.set_option("display.max_rows", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 300)
NAMES = ["H1MOM", "H1REV", "H1SEAS"]
g, ceil = wf.run_spaces(NAMES, out_csv="results_h1.csv", pooled="H1_ALL")
print("\nselection rules:", len(g), " usable_all3:", int(g.usable_all3.sum()))
print("\nTOP 8 by min_cagr\n", g.head(8).round(3).to_string(index=False))
print("\nUSABLE\n", g[g.usable_all3].round(3).to_string(index=False))
print("\nCEIL\n", ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
print(ceil[["family", "desc_dd50"]].to_string(index=False))
g.to_csv(f"{E.DATA}/h1/g_summary.csv", index=False)

dates = E.load()["dates"]
X, CFG = wf.load_fams(NAMES)
G = {f: np.load(f"{E.DATA}/h1/{f}_gross_rets.npy") for f in NAMES}
for f in NAMES:
    wf.liquidate(G[f], -0.9)
spaces = {f: [f] for f in NAMES}; spaces["H1_ALL"] = NAMES
m = dates >= wf.COMMON_START

# per-config full-sample cost drag (hindsight, descriptive only)
a, b = dates.get_loc(wf.COMMON_START), len(dates)
for f in NAMES:
    cn, mn, sn = wf.train_metrics(X[f], a, b); cg, mg, sg = wf.train_metrics(G[f], a, b)
    c = CFG[f]
    d = pd.DataFrame(dict(rebal=c.rebal, lev=c.lev, net=cn, gross=cg, ent=c.entries_per_yr, sh_net=sn, sh_gross=sg))
    print(f"\n{f}: 2020-09.. per-config medians by schedule x leverage (net CAGR, gross-of-fee CAGR, entries/yr, Sharpe net/gross, share net>0)")
    print(d.groupby(["rebal", "lev"]).agg(net=("net", "median"), gross=("gross", "median"), ent=("ent", "median"), sh_net=("sh_net", "median"),
                                          sh_gross=("sh_gross", "median"), net_pos=("net", lambda x: (x > 0).mean()), best_net=("net", "max"),
                                          best_gross=("gross", "max"), max_sh_gross=("sh_gross", "max")).round(3).to_string())

us = g[g.usable_all3].head(3)
if len(us) < 3:
    us = pd.concat([us, g[~g.usable_all3].head(3 - len(us))])
cache = {}
for _, row in us.iterrows():
    fl = spaces[row.space]
    cfg = pd.concat([CFG[f] for f in fl], ignore_index=True)
    Gc = np.concatenate([G[f] for f in fl])
    print(f"\n=== {row.space} / {row.selector}  usable_all3={row.usable_all3}  min_cagr={row.min_cagr:.3f}")
    for su in wf.SETUPS:
        r, pk = wf.walk(X, CFG, dates, fl, su, cache)[row.selector]
        rg = np.zeros(len(dates)); ent, to, gr, w = [], [], [], []
        for p in pk:
            i0, i1 = dates.get_loc(p["test_start"]), dates.get_loc(p["test_end"]) + 1
            if p["idx"]:
                rg[i0:i1] = Gc[p["idx"], i0:i1].astype(np.float64).mean(0)
            if pd.Timestamp(p["test_start"]) >= wf.COMMON_START:
                ent.append(cfg.entries_per_yr[p["idx"]].mean() if p["idx"] else 0.0)
                to.append((cfg.turnover_rt_per_yr[p["idx"]] ).mean() if p["idx"] else 0.0)
                gr.append(cfg.avg_gross[p["idx"]].mean() if p["idx"] else 0.0)
        sn, sg = E.stats(r[m]), E.stats(rg[m])
        print(f" {su}: net CAGR {sn['cagr']:.3f} mdd {sn['mdd']:.3f} sharpe {sn['sharpe']:.2f} | gross-of-fee CAGR {sg['cagr']:.3f} mdd {sg['mdd']:.3f} sharpe {sg['sharpe']:.2f}"
              f" | avg entries/yr {np.mean(ent):.0f}, 1x-notional round trips/yr {np.mean(to):.0f}, avg gross exposure {np.mean(gr):.2f}")
        last = pk[-1]
        print("   last window", last["test_start"], "..", last["test_end"], "oos_ret", round(last["oos_ret"], 3), "picks:")
        for i in last["idx"][:10]:
            print("     ", cfg.desc[i])
