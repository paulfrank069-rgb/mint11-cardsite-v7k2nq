"""Scepticism checks on the hour-of-day seasonality edge (gross of fees) + edge-per-trade of every base signal."""
import numpy as np, pandas as pd
import engine as E, wf, x_h1, x_fee_m15 as M
from x_fee_lib import hold_stats

pd.set_option("display.width", 300); pd.set_option("display.max_rows", 400); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 200)
dates = E.load()["dates"]


def sh(r, ann=365.0):
    r = np.asarray(r, float)
    return r.mean() / r.std() * np.sqrt(ann) if r.std() > 0 else 0.0


def study(name, D, S, build, bpd, mask_fn=None):
    print(f"\n==================== {name}: seasonality base signals, fixed 1x, sampled every bar, FEE 0 (gross)")
    seas = [s for s in S if s["rule"] == "seas"]
    E.FEE = 0.0
    if mask_fn is not None:
        E.rebal_mask = mask_fn
    rows, keep = [], {}
    for s in seas:
        B = build(D["P"], s)
        r, meta = E.run_grid(D, B, levs=[("fix", 1, 1)], rebals=["BAR"], bars_per_day=bpd)
        r = r[0].astype(np.float64)
        cols = list(D["P"].columns) if s["univ"].startswith("slots") else [s["univ"]]
        act = np.abs(B).sum(1) > 0
        t0 = int(np.argmax(act))
        yrs = (len(r) - t0) / bpd / 365.0
        to = np.abs(np.diff(B, axis=0)).sum() / yrs                   # 1-way notional per year (x equity)
        dser = pd.Series(np.log1p(r[t0:]), index=D["dates"][t0:]).groupby(D["dates"][t0:].normalize()).sum()
        dr = np.expm1(dser)
        d20 = dr[dr.index >= wf.COMMON_START]
        row = dict(q=int(s["q"]), side=s["side"], univ=s["univ"], start=str(D["dates"][t0].date()), sharpe_all=sh(dr), sharpe_2020_09=sh(d20),
                   cagr_2020_09=np.exp(np.log1p(d20).sum() * 365 / len(d20)) - 1, turnover_per_yr=to,
                   gross_edge_bp_per_trade=r[t0:].sum() / (to * yrs) * 1e4)
        for y, x in dr.groupby(dr.index.year):
            row[f"sh{y}"] = sh(x)
        rows.append(row); keep[len(rows) - 1] = (s, B, r, t0, dr)
    T = pd.DataFrame(rows)
    print(T.round(2).to_string())
    k = int(T.sharpe_2020_09.idxmax())
    s, B, r, t0, dr = keep[k]
    print(f"\n-- best by gross Sharpe since 2020-09: {s['base']}")
    print("gross Sharpe by year:", {c[2:]: round(T.loc[k, c], 2) for c in T.columns if c.startswith("sh2")})
    print("gross return by year:", (dr.add(1).groupby(dr.index.year).prod() - 1).round(2).to_dict())
    lg = np.log1p(dr)
    srt = np.sort(lg.values)[::-1]
    n1 = max(1, len(srt) // 100)
    print(f"concentration: total log return {lg.sum():.2f}; best 1% of days ({n1}) contribute {srt[:n1].sum():.2f}; best 5% {srt[:5*n1].sum():.2f}; "
          f"worst 1% {srt[-n1:].sum():.2f}; share of days positive {(lg > 0).mean():.2f}; without the best 1% of days total = {srt[n1:].sum():.2f}")
    # by hour of day of the EARNING bar (bar labelled by its open time)
    hr = D["dates"].hour.values
    by = pd.Series(r[t0:]).groupby(hr[t0:]).sum()
    tot = r[t0:].sum()
    print("sum of bar returns by UTC hour of the earning bar (share of total):", (by / tot).round(3).to_dict())
    fund = np.isin(hr, [23, 0, 7, 8, 15, 16])       # bars adjacent to the perp funding stamps 00/08/16 UTC
    for lab, mk in (("funding-adjacent hours (23,0,7,8,15,16)", fund), ("all other 18 hours", ~fund)):
        x = np.where(mk, r, 0.0)[t0:]
        d = pd.Series(x, index=D["dates"][t0:]).groupby(D["dates"][t0:].normalize()).sum()
        print(f"  {lab}: share of gross P&L {x.sum() / tot:.2f}, daily Sharpe of that slice {sh(d):.2f}, since 2022 {sh(d[d.index >= '2022-01-01']):.2f}")
    # which hours does the rule hold? stability of the selected set
    j = [i for i in range(B.shape[1]) if np.abs(B[:, i]).sum() > 0]
    held = pd.DataFrame({"long": pd.Series((B[t0:, j] > 0).mean(1)).groupby((hr[t0:] + 2) % 24).mean(),
                         "short": pd.Series((B[t0:, j] < 0).mean(1)).groupby((hr[t0:] + 2) % 24).mean()})
    print("fraction of time each UTC hour is held long / short (hour of the earning bar):")
    print(held.round(2).T.to_string())
    # raw unconditional seasonality: mean bar return by hour, by sub-period (in bp), first asset of the universe
    cols = list(D["P"].columns) if s["univ"].startswith("slots") else [s["univ"]]
    R = D["R"][cols].where(D["P"][cols].notna()).mean(1)
    per = pd.cut(D["dates"].year, [2016, 2019, 2021, 2023, 2026], labels=["2017-19", "2020-21", "2022-23", "2024-26"])
    tab = (R.groupby([np.asarray(per), hr]).mean().unstack(0) * 1e4 * (bpd // 24))
    print("mean return per HOUR by UTC hour and period, bp (universe average):"); print(tab.round(1).T.to_string())
    # delay test: same signal executed one bar later still (position shifted +1 bar) -> does the edge survive stale timing?
    for lag in (1, 2, bpd // 24 * 3):
        B2 = np.roll(B, lag, axis=0); B2[:lag] = 0
        r2, _ = E.run_grid(D, B2, levs=[("fix", 1, 1)], rebals=["BAR"], bars_per_day=bpd)
        d2 = np.expm1(pd.Series(np.log1p(r2[0].astype(np.float64)[t0:]), index=D["dates"][t0:]).groupby(D["dates"][t0:].normalize()).sum())
        print(f"  placebo: positions delayed by {lag} extra bar(s) (wrong hours held): gross Sharpe all {sh(d2):.2f}, since 2020-09 {sh(d2[d2.index >= wf.COMMON_START]):.2f}")
    return T


T1 = study("1h (6 coins)", x_h1.load_h1(), x_h1.specs(), x_h1.build, 24)
T2 = study("15m (BTC ETH SOL)", M.load_m15(), M.specs(), M.build, 96, M._mask15)
T1.to_csv("results_fee_seasonality_1h.csv", index=False); T2.to_csv("results_fee_seasonality_15m.csv", index=False)

# gross edge per trade for every base signal (fixed 1x, every bar, fee 0): the fee each base signal can afford before P&L is zero
print("\n==================== gross edge per unit of traded notional, by family/rule (fixed 1x BAR, fee 0, since 2020-09): median / best, in bp")
for nm, tag in (("1h", ["F00_H1MOM", "F00_H1REV", "F00_H1SEAS"]), ("15m", ["F00_M15"])):
    for f in tag:
        c = pd.read_csv(f"{E.OUT}/{f}_cfg.csv"); X = np.load(f"{E.OUT}/{f}_rets.npy")
        k = (c.rebal == "BAR") & (c.lev == "fixed 1x")
        m = dates >= wf.COMMON_START
        yrs = m.sum() / 365.0
        c = c[k].copy(); c["edge_bp"] = X[k.values][:, m].astype(np.float64).sum(1) / (c.turnover_1way_per_yr * yrs) * 1e4
        c["gross_sharpe"] = [sh(x) for x in X[k.values][:, m]]
        print(f, c.groupby(["rule", "side"]).agg(n=("edge_bp", "size"), med_edge_bp=("edge_bp", "median"), max_edge_bp=("edge_bp", "max"),
                                                 med_turnover=("turnover_1way_per_yr", "median"), med_hold_h=("avg_hold_h", "median"),
                                                 med_sharpe=("gross_sharpe", "median"), max_sharpe=("gross_sharpe", "max")).round(2).to_string())
