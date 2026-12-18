"""Tables, hindsight ceiling, baselines, live signal and the equity chart. Run after wf.py."""
import json
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import engine as E, wf, live

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50); pd.set_option("display.max_colwidth", 200)
W = pd.read_pickle(f"{E.DATA}/wf_out.pkl")
series, picks, dates = W["series"], W["picks"], W["dates"]
res = pd.read_csv("results_all.csv"); summ = pd.read_csv("results_summary.csv")
m = dates >= wf.COMMON_START
X, CFG = wf.load_fams()
out = {}

# ---------- top 5 usable (ranked by the WORST of the three walk-forward setups)
top = summ[summ.usable_all3].head(5)
ycols = [c for c in res.columns if c.startswith("y2")]
rows = []
for _, t in top.iterrows():
    r = res[(res.space == t.space) & (res.selector == t.selector)].set_index("setup")
    worst = r.cagr.idxmin()
    w = r.loc[worst]
    rows.append(dict(strategy=f"{t.space}/{t.selector}", worst_setup=worst, oos_cagr=w.cagr, cagr_range=f"{r.cagr.min():.0%}-{r.cagr.max():.0%}",
                     geo_month=w.geo_month, avg_month=w.avg_month, mdd=r.mdd_fullspan.max(), sharpe=w.sharpe, pos_months=w.pos_months,
                     win_pos=w.win_pos, ex_best=w.ex_best, is_cagr=w.is_cagr, is_mdd=w.is_mdd, is_sharpe=w.is_sharpe,
                     **{c: w[c] for c in ycols}))
top5 = pd.DataFrame(rows)
print("\n=== TOP 5 USABLE (OOS = stitched test windows 2020-09-01..2026-12-17; IS = mean over train windows of the selected configs)")
print(top5.round(3).T.to_string())
top5.to_csv("top5.csv", index=False)

# ---------- baselines on the same window
D = E.load()
def bh(weights):
    B = np.zeros(D["P"].shape)
    for a, wt in weights.items():
        B[:, D["assets"].index(a)] = wt * D["P"][a].notna().values
    r, _ = E.run_grid(D, B, levs=[("fix", 1.0, 1.0)], rebals=["ME"])
    return r[0].astype(float)
base = {"BTC buy&hold": bh({"BTC": 1}), "SPY buy&hold": bh({"SPY": 1}), "GLD buy&hold": bh({"GLD": 1}),
        "Equal weight BTC/SPY/GLD (monthly)": bh({"BTC": 1 / 3, "SPY": 1 / 3, "GLD": 1 / 3}),
        "Equal weight all 12 (monthly)": bh({a: 1 / 12 for a in D["assets"]})}
brow = []
for k, r in base.items():
    s = E.stats(r[m], dates[m]); y = pd.Series(r[m], index=dates[m]).add(1).groupby(dates[m].year).prod() - 1
    brow.append(dict(baseline=k, cagr=s["cagr"], geo_month=s["geo_month"], mdd=s["mdd"], sharpe=s["sharpe"], pos_months=s["pos_months"],
                     **{f"y{a}": b for a, b in y.items()}))
bdf = pd.DataFrame(brow); bdf.to_csv("baselines.csv", index=False)
print("\n=== BASELINES (same window, 1x, 0.1% costs)"); print(bdf.round(3).to_string(index=False))

# ---------- hindsight ceiling: best single fixed config over the whole OOS window (NOT achievable, upper bound only)
a, b = dates.get_loc(wf.COMMON_START), len(dates)
best = []
for f in X:
    cagr, mdd, sh = wf.train_metrics(X[f], a, b)
    ok = mdd <= 0.5
    i = np.argmax(np.where(ok, cagr, -9)); j = np.argmax(cagr)
    best.append(dict(family=f, n=len(cagr), best_cagr_dd50=cagr[i], its_mdd=mdd[i], desc=CFG[f].desc[i],
                     best_cagr_any=cagr[j], its_mdd_any=mdd[j], n_above_790pct=int((cagr >= 7.9).sum()),
                     n_dd50_above_100pct=int((ok & (cagr >= 1.0)).sum())))
hd = pd.DataFrame(best); hd.to_csv("hindsight_ceiling.csv", index=False)
print("\n=== HINDSIGHT CEILING per family (best fixed config 2020-09..2026-12, chosen with full hindsight)")
print(hd.drop(columns="desc").round(3).to_string(index=False)); print(hd[["family", "desc"]].to_string(index=False))
# oracle that re-picks the best DD<=50% config every 6 months with perfect foresight of that window
orc = 1.0
for (_, b0, c0) in wf.windows(dates, "R3"):
    bw = -1
    for f in X:
        cg, md, _ = wf.train_metrics(X[f], b0, c0)
        tot = (1 + cg) ** ((c0 - b0) / 365) - 1
        bw = max(bw, np.where(md <= 0.5, tot, -1).max())
    orc *= 1 + bw
print("perfect-foresight oracle (best config per 6m window, DD<=50% inside window): geo monthly =",
      round(orc ** (1 / (m.sum() / 365 * 12)) - 1, 3))

# ---------- today's signal for #1 (R3 setup: trained 2023-09-01..2026-08-31, live window from 2026-09-01)
t1 = top.iloc[0]
pk = picks[(t1.space, t1.selector, "R3")][-1]
fams = wf.FAMS if t1.space == "ALL" else [t1.space]
cfg_all = pd.concat([CFG[f] for f in fams], ignore_index=True)
sel = cfg_all.iloc[pk["idx"]]
print(f"\n=== #1 = {t1.space}/{t1.selector}; live book = {len(sel)} configs trained {pk['train_start']}..{pk['test_start']}")
print(sel.groupby(["rule", "univ", "rebal", "lev"]).size().sort_values(ascending=False).head(15).to_string() if "univ" in sel else sel.desc.head(10).to_string())
sel.to_csv("live_book_top1.csv", index=False)
tgt, held, chk = [], [], []
for _, row in sel.iterrows():
    tr = live.trace_cfg(row)
    nxt = tr["target"] if tr["pending"] else tr["held"].iloc[-1]
    tgt.append(nxt); held.append(tr["held"].iloc[-1])
    if len(chk) < 3:  # cross-check the independent python loop against the numba engine output
        dd = E.to_daily(tr["rets"][None, :], tr["D"]["dates"], dates)[0] if row["family"].startswith("H4") else tr["rets"]
        Xr = np.load(f"{E.OUT}/{row['family']}_rets.npy", mmap_mode="r")[int(row.name) if t1.space != "ALL" else 0]
        chk.append(float(np.abs(dd - Xr).max()) if t1.space != "ALL" else np.nan)
print("engine vs independent re-implementation, max abs daily diff:", chk)
sig = pd.DataFrame({"held_now": pd.concat(held, axis=1).mean(1), "target_next_bar": pd.concat(tgt, axis=1).mean(1)})
sig.loc["CASH"] = 1 - sig.sum()
print("signal as of last bar close:", tr["D"]["dates"][-1], "(bar open time, UTC)"); print(sig.round(4).to_string())
sig.to_csv("signal_today.csv")

# ---------- equity chart (static PNG, log scale)
cols = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
fig, ax = plt.subplots(figsize=(11, 6.2), dpi=160)
d = dates[m]
ends = []
for (k, r), ls in zip(base.items(), ["-", "--", ":", "-."]):
    if "all 12" in k: continue
    eq = np.cumprod(1 + r[m]); ax.plot(d, eq, color="#9c9c9c", lw=1.2, ls=ls, label=k);
for i, row in top5.iterrows():
    sp, se = row.strategy.split("/")
    eq = np.cumprod(1 + series[(sp, se, row.worst_setup)][m])
    ax.plot(d, eq, color=cols[i], lw=2, label=f"#{i + 1} {row.strategy} ({row.worst_setup})  {row.oos_cagr:.0%}/yr, maxDD {row.mdd:.0%}")
tgt20 = 1.2 ** (np.arange(m.sum()) / 30.44)
ax.plot(d, tgt20, color="#191919", lw=1, ls=(0, (1, 2))); ax.text(d[150], 1.2 ** (150 / 30.44) * 1.5, "20%/month target path", fontsize=8, color="#191919", rotation=62)
ax.set_yscale("log"); ax.set_ylim(0.5, 60)
ax.set_yticks([0.5, 1, 2, 5, 10, 20, 50]); ax.set_yticklabels(["0.5x", "1x", "2x", "5x", "10x", "20x", "50x"])
ax.grid(True, which="major", color="#efefef", lw=0.8); ax.set_axisbelow(True)
for s in ("top", "right"): ax.spines[s].set_visible(False)
for s in ("left", "bottom"): ax.spines[s].set_color("#cccccc")
ax.tick_params(colors="#666666", labelsize=9)
ax.set_title("Out-of-sample equity, stitched walk-forward test windows (worst of the three setups shown), growth of 1, log scale",
             fontsize=10.5, loc="left", color="#191919")
ax.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0.12, 1.0), labelcolor="#191919")
fig.text(0.01, 0.01, "Net of 0.1% costs, 6% borrow above 1x, next-bar execution. Parameters chosen on train windows only. Grey = buy & hold baselines.",
         fontsize=7.5, color="#666666")
fig.tight_layout(rect=(0, 0.02, 1, 1)); fig.savefig("equity_curve.png")
print("saved equity_curve.png")
