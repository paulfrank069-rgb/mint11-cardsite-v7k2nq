"""True fresh-start hindsight ceiling for the `lev` extension: every config restarted with new capital on 2020-09-01
(signals built on full history; so configs that blew up before 2020-09 get a second life). Close-only, and with intrabar wipe at 80% / 50%."""
import numpy as np, pandas as pd
import engine as E, fam_h4, fam_ls, wf
from x_lev import LEVS, excursions, gridw
D4 = E.load_4h(); XL, XS = excursions(D4); dd = E.load()["dates"]
s0 = D4["dates"].get_loc(pd.Timestamp("2020-07-01")); a0 = D4["dates"].get_loc(pd.Timestamp("2020-09-01"))
Ds = dict(dates=D4["dates"][s0:], R=D4["R"].iloc[s0:], tradable=D4["tradable"][s0:])
rules, univs = fam_h4.grid("H4TREND")
sigs = [("LEVH4", f"{r}{p}|{u}", fam_h4.build(D4["P"], r, u, **p)) for r, p in rules for u in univs]
specs4 = [("ma", u, f, s) for u in ["BTC", "ETH", "SOL", "crypto"] for f, s in fam_ls.MA4] + [("xs", "crypto", L, K) for L in (30, 60, 120, 360) for K in (1, 2, 3)]
sigs += [("LEVLS", f"{k}|{u}|{p1}|{p2}", fam_ls.build(D4["P"], k, u, p1, p2, D4["assets"])) for k, u, p1, p2 in specs4]
dl = dd[dd >= "2020-09-01"]
rows = []
for fam, nm, B in sigs:
    B = np.nan_to_num(B).copy(); B[:a0] = 0.0
    for tn, thr in (("close", -1e9), ("ib80", -0.8), ("ib50", -0.5)):
        r, _ = gridw(Ds, B[s0:], XL[s0:], XS[s0:], thr)
        x = E.to_daily(r, Ds["dates"], dl); wf.liquidate(x, -0.9)
        cg, md, sh = wf.train_metrics(x, 0, x.shape[1])
        for c in range(len(cg)):
            l = LEVS[c % len(LEVS)]
            rows.append(dict(fam=fam, sig=nm, rebal=("BAR", "D")[c // len(LEVS)], lev=f"{l[0]} {l[1]:g} cap {l[2]:g}", mode=l[0], cap=l[2], thr=tn, cagr=cg[c], mdd=md[c], sharpe=sh[c]))
t = pd.DataFrame(rows); t.to_csv("results_lev_fresh.csv", index=False)
pd.set_option("display.width", 250)
def summ(d):
    ok = d[d.mdd <= 0.5]
    b = d.loc[d.cagr.idxmax()]
    return pd.Series(dict(n=len(d), wiped=int((d.cagr <= -0.99).sum()), lose=int((d.cagr < 0).sum()), best_any=b.cagr, its_mdd=b.mdd,
                          best_dd50=ok.cagr.max() if len(ok) else np.nan, mdd_dd50=ok.loc[ok.cagr.idxmax()].mdd if len(ok) else np.nan,
                          n790=int((d.cagr >= 7.9).sum()), n790dd50=int((ok.cagr >= 7.9).sum()), max_sharpe=d.sharpe.max()))
print("per leverage variant x liquidation model (both families)")
print(t.groupby(["lev", "thr"], sort=False).apply(summ).round(3).to_string())
print("cumulative by cap")
for cap in (3, 5, 10, 20):
    for thr in ("close", "ib80", "ib50"):
        d = t[(t.cap <= cap) & (t.thr == thr)]; s = summ(d); b = d.loc[d.cagr.idxmax()]; ok = d[d.mdd <= 0.5]
        print(cap, thr, s.round(3).to_dict(), "| best any:", b.fam, b.sig, b.lev, b.rebal, "| best dd50:", (lambda o: (o.fam, o.sig, o.lev, o.rebal))(ok.loc[ok.cagr.idxmax()]) if len(ok) else None)
