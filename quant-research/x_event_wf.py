"""Walk-forward + diagnostics for the `event` extension."""
import sys
import numpy as np, pandas as pd
import engine as E, wf
import x_alts as A, x_event as X
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 220); pd.set_option("display.max_rows", 400)
FAMS = ["EVLIST", "EVVOL", "EVCRASH", "EVHIGH"]
g, ceil = wf.run_spaces(FAMS, out_csv="results_event.csv", pooled="EV_ALL")
g.to_csv("results_event_summary.csv", index=False); ceil.to_csv("results_event_ceiling.csv", index=False)
print("rules", len(g), "usable_all3", int(g.usable_all3.sum()))
print(g.head(12).round(3).to_string(index=False))
print("USABLE:"); print(g[g.usable_all3].round(3).to_string(index=False))
print(ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
print(ceil[["family", "desc_dd50"]].to_string(index=False))

# ---- stitched OOS series for every (space, selector, setup): stats from 2022-01, picks
dates = E.load()["dates"]
Xr, CFG = wf.load_fams(FAMS)
spaces = {f: [f] for f in FAMS}; spaces["EV_ALL"] = FAMS
cache, ser, pk = {}, {}, {}
for sp, fl in spaces.items():
    for su in wf.SETUPS:
        for s, (r, p) in wf.walk(Xr, CFG, dates, fl, su, cache).items():
            ser[(sp, s, su)] = r; pk[(sp, s, su)] = p
pd.to_pickle(dict(ser=ser, pk=pk), f"{E.DATA}/event_wf.pkl")
m22 = dates >= pd.Timestamp("2022-01-01")
rows = []
for (sp, s, su), r in ser.items():
    st = E.stats(r[m22]); rows.append(dict(space=sp, selector=s, setup=su, cagr22=st["cagr"], mdd22=st["mdd"], sharpe22=st["sharpe"]))
r22 = pd.DataFrame(rows).groupby(["space", "selector"]).agg(min_cagr22=("cagr22", "min"), max_mdd22=("mdd22", "max"), min_sharpe22=("sharpe22", "min")).reset_index()
g2 = g.merge(r22, on=["space", "selector"])
g2.to_csv("results_event_summary.csv", index=False)
print("\nFROM 2022-01 (stitched OOS):"); print(g2[["space", "selector", "usable_all3", "min_cagr", "max_mdd", "min_cagr22", "max_mdd22", "min_sharpe22"]].head(15).round(3).to_string(index=False))
# hindsight ceilings from 2022-01
a, b = dates.get_loc(pd.Timestamp("2022-01-01")), len(dates)
print("\nhindsight ceiling 2022-01..end:")
for f in FAMS:
    cg, md, sh = wf.train_metrics(Xr[f], a, b); ok = md <= 0.5; i = int(np.argmax(np.where(ok, cg, -9)))
    print(f, "best cagr dd<=50:", round(cg[i], 3), "mdd", round(md[i], 3), "sharpe", round(sh[i], 2), "| max sharpe", round(sh.max(), 2), "|", CFG[f].desc[i])
# full-period per-config table
a0 = dates.get_loc(wf.COMMON_START)
allc = []
for f in FAMS:
    cg, md, sh = wf.train_metrics(Xr[f], a0, b); c = CFG[f].copy(); c["cagr"] = cg; c["mdd"] = md; c["sharpe"] = sh
    cg, md, sh = wf.train_metrics(Xr[f], a, b); c["cagr22"] = cg; c["mdd22"] = md; c["sharpe22"] = sh
    allc.append(c)
allc = pd.concat(allc); allc.to_csv("results_event_configs.csv", index=False)
u = allc[allc.lev == "fixed 1x"]
print("\nunlevered configs (hindsight, 2020-09..): share with cagr>0 by family/side")
print(u.assign(pos=u.cagr > 0).groupby(["fam", "side"]).agg(n=("pos", "size"), share_pos=("pos", "mean"), med_cagr=("cagr", "median"), best_cagr=("cagr", "max"), med_sharpe=("sharpe", "median"), best_sharpe=("sharpe", "max"), med_cagr22=("cagr22", "median"), best_sharpe22=("sharpe22", "max")).round(3).to_string())
