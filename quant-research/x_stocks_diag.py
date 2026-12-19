"""Post-hoc sanity diagnostics (NOT part of the fixed grid): independent re-computation and hindsight-list stress."""
import numpy as np, pandas as pd
import engine as E, x_stocks as S
D, U, d = S.load(); P = D["P"]; dates = D["dates"]
m = dates >= "2012-01-01"
# 1) independent pandas re-computation of 'top 5 stocks by 120d return, month-end, 1x' (no costs, trade at next close)
X = P[U["stk"]]; s = X / X.shift(120) - 1
me = dates[dates.is_month_end]
W = pd.DataFrame(0.0, index=dates, columns=X.columns)
for t in me:
    top = s.loc[t].dropna().nlargest(5).index
    W.loc[t, top] = 0.2
W = W.where(pd.Series(dates.isin(me), index=dates), np.nan).ffill().fillna(0)
r = (W.shift(2) * X.pct_change(fill_method=None).fillna(0)).sum(1)   # held from t+2 (sample t, trade close t+1); no drift, no cost
print("independent (monthly reset weights, no cost):", {k: round(v, 3) for k, v in E.stats(r[m].values).items()})
B = S.rot(P, U["stk"], 120, False, 5, False)
print("min top5 score at month ends since 2012:", float(pd.Series([s.loc[t].dropna().nlargest(5).min() for t in me if t >= pd.Timestamp('2012-01-01')]).min()))
# which names carried it
hold = pd.DataFrame(B, index=dates, columns=P.columns)[U["stk"]].loc[me[me >= "2012-01-01"]]
print("months held (top 12):", (hold > 0).sum().sort_values(ascending=False).head(12).to_dict())
contrib = (W.shift(2) * X.pct_change(fill_method=None).fillna(0))[m].sum().sort_values(ascending=False)
print("sum of daily contribution by name (top 10):", contrib.head(10).round(2).to_dict(), "total", round(contrib.sum(), 2))
# 2) hindsight stress: same plain rule on reduced lists
full = (X.iloc[-1] / X.apply(lambda c: c.dropna().iloc[0])) ** (365 / X.notna().sum()) - 1
best10 = list(full.sort_values(ascending=False).head(10).index)
hb = ["COIN", "MSTR", "PLTR", "SHOP", "UBER", "SMCI"]
print("10 best full-period names:", best10)
def run(cols, tag):
    for L, K in ((120, 5), (250, 3)):
        B = S.rot(P, cols, L, False, K, False)
        r, meta = E.run_grid(D, B, levs=[("fix", 1, 1), ("vt", 0.4, 3)], rebals=["ME"])
        for k, mt in enumerate(meta):
            a = E.stats(r[k][m].astype(float)); b = E.stats(r[k][dates >= "2020-09-01"].astype(float))
            print(f"{tag:28s} top{K} {L}d {mt['lev']:26s} 2012+: cagr {a['cagr']:.3f} mdd {a['mdd']:.3f} sh {a['sharpe']:.2f} | 2020-09+: cagr {b['cagr']:.3f} mdd {b['mdd']:.3f} sh {b['sharpe']:.2f}")
    Bq = np.zeros(D["R"].shape); ix = [D["assets"].index(c) for c in cols]; Bq[:, ix] = P[cols].notna().values
    Bq = Bq / np.maximum(Bq.sum(1, keepdims=True), 1)
    r, _ = E.run_grid(D, Bq, levs=[("fix", 1, 1)], rebals=["ME"]); a = E.stats(r[0][m].astype(float)); b = E.stats(r[0][dates >= "2020-09-01"].astype(float))
    print(f"{tag:28s} equal-weight buy&hold 1x                2012+: cagr {a['cagr']:.3f} mdd {a['mdd']:.3f} sh {a['sharpe']:.2f} | 2020-09+: cagr {b['cagr']:.3f} mdd {b['mdd']:.3f} sh {b['sharpe']:.2f}")
run(U["stk"], "all 60")
run([c for c in U["stk"] if c not in hb], "minus 6 high-beta")
run([c for c in U["stk"] if c not in best10], "minus 10 best performers")
run([c for c in U["stk"] if c not in best10 + hb], "minus both")
