"""Walk-forward evaluation of the pairs families at 0.1% fee, 0.02% fee (L_) and zero fee (Z_, diagnostic)."""
import sys
import numpy as np, pandas as pd
import engine as E, wf
pd.set_option("display.width", 330); pd.set_option("display.max_rows", 400); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 400)
dates = E.load()["dates"]
btc = E.load(universe=["BTC"])["R"]["BTC"].values
m20 = dates >= wf.COMMON_START
m22 = dates >= pd.Timestamp("2022-01-01")
for pre, fee in (("", 0.001), ("L_", 0.0002), ("Z_", 0.0)):
    E.FEE = fee
    names = [pre + f for f in ("PAIRZ", "XSREV", "BETAN")]
    tag = {"": "pairs", "L_": "pairs_lowfee", "Z_": "pairs_zerofee"}[pre]
    g, ceil = wf.run_spaces(names, out_csv=f"results_{tag}.csv", pooled=pre + "PAIRS_ALL")
    g.to_csv(f"results_{tag}_summary.csv", index=False); ceil.to_csv(f"results_{tag}_ceiling.csv", index=False)
    print(f"\n################ fee {fee:.4%}  selection rules: {len(g)}  usable_all3: {int(g.usable_all3.sum())}")
    print("TOP 8 by min_cagr\n", g.head(8).round(3).to_string(index=False))
    print("USABLE\n", g[g.usable_all3].round(3).to_string(index=False))
    print("CEIL\n", ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
    print(ceil[["family", "desc_dd50"]].to_string(index=False))
    X, CFG = wf.load_fams(names)
    spaces = {f: [f] for f in names}; spaces[pre + "PAIRS_ALL"] = names
    # hindsight description of the grid: per family x timeframe, 2020-09.. metrics of fixed configs
    a, b = dates.get_loc(wf.COMMON_START), len(dates)
    for f in names:
        cg, md, sh = wf.train_metrics(X[f], a, b)
        c = CFG[f].assign(cagr=cg, mdd=md, sharpe=sh)
        print(f"\n{f}: fixed configs 2020-09.. (hindsight, descriptive)")
        print(c.groupby("tf").agg(n=("cagr", "size"), med_cagr=("cagr", "median"), best_cagr=("cagr", "max"), share_pos=("cagr", lambda x: (x > 0).mean()),
                                  med_sharpe=("sharpe", "median"), max_sharpe=("sharpe", "max"), med_mdd=("mdd", "median")).round(3).to_string())
        u = c[c.lev == "fixed 1x"]
        key = [k for k in ("tf", "port", "W", "e", "n", "K", "resid", "L", "rebal") if k in u]
        print(u[key + ["cagr", "mdd", "sharpe", "base_gross", "base_turnover_per_bar"]].sort_values("sharpe", ascending=False).head(12).round(3).to_string(index=False))
        cb = np.array([np.corrcoef(X[f][i, a:b], btc[a:b])[0, 1] if X[f][i, a:b].std() > 0 else np.nan for i in range(len(c))])
        print(" corr of config daily returns with BTC: median %.3f, 5%%..95%% %.3f..%.3f" % (np.nanmedian(cb), np.nanpercentile(cb, 5), np.nanpercentile(cb, 95)))
    # detail of the best rules
    us = g[g.usable_all3].head(3)
    if len(us) < 3:
        us = pd.concat([us, g[~g.usable_all3].head(3 - len(us))])
    cache = {}
    for _, row in us.iterrows():
        fl = spaces[row.space]
        cfg = pd.concat([CFG[f] for f in fl], ignore_index=True)
        print(f"\n=== {row.space} / {row.selector}  usable_all3={row.usable_all3}  min_cagr={row.min_cagr:.3f}")
        for su in wf.SETUPS:
            r, pk = wf.walk(X, CFG, dates, fl, su, cache)[row.selector]
            s20, s22 = E.stats(r[m20], dates[m20]), E.stats(r[m22], dates[m22])
            yr = pd.Series(r[m20], index=dates[m20]).add(1).groupby(dates[m20].year).prod() - 1
            print(f" {su}: 2020-09.. CAGR {s20['cagr']:.3f} mdd {s20['mdd']:.3f} sharpe {s20['sharpe']:.2f} | 2022-01.. CAGR {s22['cagr']:.3f} mdd {s22['mdd']:.3f} sharpe {s22['sharpe']:.2f}"
                  f" | corr with BTC daily {np.corrcoef(r[m20], btc[m20])[0, 1]:.3f} (2022.. {np.corrcoef(r[m22], btc[m22])[0, 1]:.3f}) | years {yr.round(3).to_dict()}")
            last = pk[-1]
            print("   last window", last["test_start"], "..", last["test_end"], "oos_ret", round(last["oos_ret"], 3), "n picks", len(last["idx"]))
            for i in last["idx"][:5]:
                print("     ", cfg.desc[i], "| avg_gross", round(cfg.avg_gross[i], 2))
