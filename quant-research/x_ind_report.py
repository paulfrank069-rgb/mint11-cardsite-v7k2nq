"""Indicator league tables + cut-loss tables + walk-forward for INDLO / INDLS / INDSTOP.
All league numbers are FULL-WINDOW DESCRIPTIVE statistics of pre-declared settings at fixed 1x, net of costs."""
import sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr
import engine as E, wf
from x_ind import IND, STOPS, BOOKS, FULL, DD, TDAY, PNAME

pd.set_option("display.width", 260); pd.set_option("display.max_rows", 400); pd.set_option("display.max_columns", 60)
dates = DD["dates"]
WIN = {"2020-09..2026-12": ("2020-09-01", "2026-12-17"), "2022-01..2026-12": ("2022-01-01", "2026-12-17"),
       "2020-09..2021-12": ("2020-09-01", "2021-12-31")}
POS = pd.read_pickle(f"{E.DATA}/ind/pos.pkl")
BOOKD = {b: (tf, cols) for b, tf, cols in BOOKS}


def rstats(r, w):
    a, b = WIN[w]; m = (dates >= a) & (dates <= b)
    s = E.stats(r[m])
    return s["cagr"], s["mdd"], s["sharpe"]


def usable(r):
    """same three tests as wf.evaluate, applied to a FIXED config on 2020-09-01.. (6-month windows from 1 Mar / 1 Sep)."""
    m = dates >= "2020-09-01"; s = pd.Series(r[m].astype(float), index=dates[m])
    key = (s.index.year * 2 + ((s.index.month >= 3) & (s.index.month <= 8)).astype(int) - (s.index.month < 3).astype(int) * 1)
    w = s.add(1).groupby(key).prod() - 1
    st = E.stats(s.values)
    return bool(st["mdd"] <= 0.5 and (w > 0).mean() > 0.5 and np.prod(1 + np.delete(w.values, np.argmax(w.values))) - 1 > 0)


_tc = {}
def trades(tf, ind, pi, stop, book, w):
    """Trade statistics from position state changes; fills at the next bar close (as the engine), 0.1% per side."""
    k = (tf, ind, pi, stop, book, w)
    if k in _tc: return _tc[k]
    D = FULL[tf]; a, b = pd.Timestamp(WIN[w][0]), pd.Timestamp(WIN[w][1]) + pd.Timedelta(days=1)
    pos = POS[(tf, ind, pi, stop)]; rets = []; inm = 0; nb = 0; yrs = 0.0
    for c in BOOKD[book][1]:
        j = D["assets"].index(c)
        ok = D["P"][c].notna().values
        if tf == "d" and c in ("SPY", "GLD"): ok = ok & TDAY.values
        p = pos[ok, j].astype(np.int8); px = D["P"][c].values[ok]; d = D["dates"][ok]; n = len(p)
        inw = np.asarray((d >= a) & (d < b))
        if inw.sum() == 0: continue
        inm += p[inw].sum(); nb += inw.sum(); yrs += (d[inw][-1] - d[inw][0]).days / 365.25
        dp = np.diff(np.concatenate([[0], p, [0]]))
        ent = np.where(dp == 1)[0]; ex = np.where(dp == -1)[0]          # ex = first bar flat (may be n)
        for e, x in zip(ent, ex):
            ee, xx = min(e + 1, n - 1), min(x + 1, n - 1)
            if xx > ee and inw[ee]:
                rets.append(px[xx] / px[ee] * (1 - E.FEE) ** 2 - 1)
    rets = np.array(rets); win = rets[rets > 0]; los = rets[rets <= 0]
    out = dict(time_in_mkt=inm / max(nb, 1), trades_yr=len(rets) / max(yrs, 1e-9),
               win_rate=len(win) / max(len(rets), 1), avg_win=win.mean() if len(win) else np.nan,
               avg_loss=los.mean() if len(los) else np.nan, n_trades=len(rets))
    out["win_loss_ratio"] = out["avg_win"] / abs(out["avg_loss"]) if len(win) and len(los) else np.nan
    _tc[k] = out
    return out


def main():
    lo, ls, sp = [(np.load(f"{E.OUT}/{f}_rets.npy"), pd.read_csv(f"{E.OUT}/{f}_cfg.csv")) for f in ("INDLO", "INDLS", "INDSTOP")]
    bh = np.load(f"{E.DATA}/ind/bh_rets.npy")
    print("configs:", {f: x[0].shape for f, x in zip(("INDLO", "INDLS", "INDSTOP"), (lo, ls, sp))})
    print("max |daily ret| fixed-1x:", {f: float(np.abs(x[0][(x[1].lev_mode == 'fix').values]).max()) for f, x in zip(("INDLO", "INDLS", "INDSTOP"), (lo, ls, sp))})

    # ---------------- detail rows: every fixed-1x config, every window
    rows = []
    for side, (X, C) in (("long/flat", lo), ("long/short", ls), ("long/flat+stop", sp)):
        for i in np.where(C.lev_mode == "fix")[0]:
            c = C.iloc[i]
            for w in WIN:
                cg, md, sh = rstats(X[i], w)
                row = dict(window=w, side=side, ind=c.ind, pset=c.pset, param=c.param, stop=c.stop, book=c.book, cagr=cg, mdd=md, sharpe=sh)
                if side != "long/short":
                    row.update(trades(c.tf, c.ind, PNAME.index(c.pset), c.stop, c.book, w))
                if w == "2020-09..2026-12": row["usable_fixed"] = usable(X[i])
                rows.append(row)
    for bi, (b, tf, cols) in enumerate(BOOKS):
        for w in WIN:
            cg, md, sh = rstats(bh[bi], w)
            rows.append(dict(window=w, side="buy&hold", ind="BUY&HOLD", pset="std", param="", stop="none", book=b, cagr=cg, mdd=md, sharpe=sh,
                             time_in_mkt=1.0, trades_yr=0.0, usable_fixed=usable(bh[bi]) if w == "2020-09..2026-12" else np.nan))
    det = pd.DataFrame(rows)
    det.to_csv("indicator_league_detail.csv", index=False)
    bhd = det[det.side == "buy&hold"].set_index(["window", "book"])

    print("\nBUY & HOLD per book (benchmark), fixed 1x, net:")
    print(det[det.side == "buy&hold"].pivot(index="book", columns="window", values=["cagr", "mdd", "sharpe"]).round(2).to_string())

    # ---------------- (1) league
    agg = dict(cagr=("cagr", "mean"), med_cagr=("cagr", "median"), mdd=("mdd", "mean"), worst_mdd=("mdd", "max"), sharpe=("sharpe", "mean"),
               time_in_mkt=("time_in_mkt", "mean"), trades_yr=("trades_yr", "mean"), win_rate=("win_rate", "mean"),
               avg_win=("avg_win", "mean"), avg_loss=("avg_loss", "mean"), win_loss_ratio=("win_loss_ratio", "mean"),
               books_sharpe_gt_bh=("beat_sh", "sum"), books_mdd_lt_bh=("beat_dd", "sum"), books_cagr_gt_bh=("beat_cg", "sum"))
    L = det[det.side.isin(["long/flat", "buy&hold"])].copy()
    for col, src, sgn in (("beat_sh", "sharpe", 1), ("beat_dd", "mdd", -1), ("beat_cg", "cagr", 1)):
        ref = bhd[src].reindex(pd.MultiIndex.from_frame(L[["window", "book"]])).values
        L[col] = (sgn * (L[src].values - ref) > 0).astype(int)
    league = L.groupby(["window", "side", "ind", "pset", "param"], dropna=False).agg(**agg).reset_index()
    lsg = det[det.side == "long/short"].groupby(["window", "ind", "pset"]).agg(ls_cagr=("cagr", "mean"), ls_mdd=("mdd", "mean"), ls_sharpe=("sharpe", "mean")).reset_index()
    league = league.merge(lsg, on=["window", "ind", "pset"], how="left")
    league["rule"] = [IND[i][2].format(IND[i][1][PNAME.index(p)]) if i in IND else "hold 100% always (1/N per asset in the multi-asset books)" for i, p in zip(league.ind, league.pset)]
    league = league.sort_values(["window", "sharpe"], ascending=[True, False])
    league.to_csv("indicator_league.csv", index=False)
    cols = ["ind", "param", "cagr", "med_cagr", "mdd", "worst_mdd", "sharpe", "time_in_mkt", "trades_yr", "win_rate", "avg_win", "avg_loss", "win_loss_ratio",
            "books_sharpe_gt_bh", "books_mdd_lt_bh", "books_cagr_gt_bh", "ls_cagr", "ls_mdd", "ls_sharpe"]
    for w in list(WIN)[:2]:
        t = league[(league.window == w) & (league.pset == "std")]
        print(f"\n(1) INDICATOR LEAGUE  window {w}  standard params, long/flat, fixed 1x, net; mean over 9 books; ranked by Sharpe"
              f"\n    (ls_* = same indicator long/short). FULL-WINDOW DESCRIPTIVE, pre-declared settings, NOT walk-forward picks")
        print(t[cols].round(3).to_string(index=False))
    w = "2020-09..2026-12"
    print("\n(1b) all 51 indicator x parameter sets, long/flat, window", w, "(mean over 9 books)")
    t = league[(league.window == w) & (league.side != "buy&hold")]
    print(t[["ind", "pset", "param", "cagr", "mdd", "sharpe", "time_in_mkt", "trades_yr", "win_rate", "books_sharpe_gt_bh", "ls_sharpe"]].round(3).to_string(index=False))
    print("\n(1c) Sharpe per book, standard params long/flat, window", w)
    t = det[(det.window == w) & (det.pset == "std") & det.side.isin(["long/flat", "buy&hold"])].pivot(index="ind", columns="book", values="sharpe")
    print(t.assign(mean=t.mean(1)).sort_values("mean", ascending=False).round(2).to_string())
    print("\n(1d) CAGR per book, standard params long/flat, window", w)
    t = det[(det.window == w) & (det.pset == "std") & det.side.isin(["long/flat", "buy&hold"])].pivot(index="ind", columns="book", values="cagr")
    print(t.assign(mean=t.mean(1)).sort_values("mean", ascending=False).round(2).to_string())
    print("\n(1e) max DD per book, standard params long/flat, window", w)
    t = det[(det.window == w) & (det.pset == "std") & det.side.isin(["long/flat", "buy&hold"])].pivot(index="ind", columns="book", values="mdd")
    print(t.assign(mean=t.mean(1)).sort_values("mean").round(2).to_string())

    # ---------------- (2) stops
    S = det[det.side == "long/flat+stop"]
    base = S[S.stop == "none"].set_index(["window", "ind", "book"])
    S = S.join(base[["cagr", "mdd", "sharpe", "time_in_mkt", "trades_yr"]].add_prefix("b_"), on=["window", "ind", "book"])
    for c in ("cagr", "mdd", "sharpe", "time_in_mkt", "trades_yr"):
        S["d_" + c] = S[c] - S["b_" + c]
    S["imp_sh"] = (S.d_sharpe > 1e-9).astype(float); S["red_dd"] = (S.d_mdd < -1e-9).astype(float); S["imp_cagr"] = (S.d_cagr > 1e-9).astype(float)
    S["same"] = ((S.d_sharpe.abs() < 1e-9) & (S.d_mdd.abs() < 1e-9)).astype(float)
    stops = S.groupby(["window", "stop"]).agg(cagr=("cagr", "mean"), mdd=("mdd", "mean"), sharpe=("sharpe", "mean"), d_cagr=("d_cagr", "mean"),
        med_d_cagr=("d_cagr", "median"), d_mdd=("d_mdd", "mean"), d_sharpe=("d_sharpe", "mean"), share_sharpe_up=("imp_sh", "mean"),
        share_mdd_down=("red_dd", "mean"), share_cagr_up=("imp_cagr", "mean"), share_unchanged=("same", "mean"),
        d_time_in_mkt=("d_time_in_mkt", "mean"), d_trades_yr=("d_trades_yr", "mean"), win_rate=("win_rate", "mean"), n=("cagr", "size")).reset_index()
    order = [s[0] for s in STOPS]
    stops["o"] = stops.stop.map(order.index); stops = stops.sort_values(["window", "o"]).drop(columns="o")
    stops.to_csv("indicator_stops.csv", index=False)
    for w in list(WIN)[:2]:
        print(f"\n(2) CUT-LOSS OVERLAYS  window {w}: mean over 17 indicators x 9 books (153 cases), fixed 1x, net; d_* = change vs no stop")
        print(stops[stops.window == w].drop(columns="window").round(3).to_string(index=False))
    w = "2020-09..2026-12"
    S["grp"] = S.book.map(lambda b: "4h coins" if b.startswith("4h") else ("daily coins" if b in ("d_BTC", "d_ETH") else ("SPY/GLD" if b in ("d_SPY", "d_GLD") else "daily 12-asset")))
    print("\n(2b) by book group, window", w, ": mean change in Sharpe / max DD vs no stop")
    t = S[S.window == w].groupby(["stop", "grp"]).agg(d_sharpe=("d_sharpe", "mean"), d_mdd=("d_mdd", "mean"), d_cagr=("d_cagr", "mean")).unstack("grp")
    print(t.reindex(order).round(3).to_string())
    TREND = ["SMAX", "EMAX", "PSMA", "MACD", "RSIT", "BBBO", "DON", "ST", "ADX", "ICHI", "ATRT", "TSMOM", "KELT", "PSAR", "STOCH"]
    S["kind"] = np.where(S.ind.isin(["RSIMR", "BBMR"]), "mean-reversion (2)", "trend/momentum (15)")
    print("\n(2c) by indicator type, window", w)
    t = S[S.window == w].groupby(["stop", "kind"]).agg(d_sharpe=("d_sharpe", "mean"), d_mdd=("d_mdd", "mean"), d_cagr=("d_cagr", "mean"), sh_up=("imp_sh", "mean")).unstack("kind")
    print(t.reindex(order).round(3).to_string())
    print("\n(2d) per indicator: change in Sharpe vs no stop, window", w, "(mean over 9 books)")
    t = S[S.window == w].pivot_table(index="ind", columns="stop", values="d_sharpe")[order[1:]]
    print(t.round(2).to_string())
    print("\n(2e) per indicator: change in max DD vs no stop, window", w, "(mean over 9 books)")
    t = S[S.window == w].pivot_table(index="ind", columns="stop", values="d_mdd")[order[1:]]
    print(t.round(2).to_string())

    # ---------------- (3) best combos
    g = S[S.window == w].groupby(["ind", "stop"]).agg(books_usable=("usable_fixed", "sum"), sharpe=("sharpe", "mean"), min_sharpe=("sharpe", "min"),
        cagr=("cagr", "mean"), mdd=("mdd", "mean"), worst_mdd=("mdd", "max"), win_rate=("win_rate", "mean"), trades_yr=("trades_yr", "mean")).reset_index()
    g2 = S[S.window == "2022-01..2026-12"].groupby(["ind", "stop"]).agg(sharpe_2022=("sharpe", "mean"), cagr_2022=("cagr", "mean"), mdd_2022=("mdd", "mean")).reset_index()
    g = g.merge(g2, on=["ind", "stop"]).sort_values(["books_usable", "sharpe"], ascending=False)
    g.to_csv("indicator_combos.csv", index=False)
    print("\n(3) (indicator + stop) combinations, fixed rule on all 9 books, window", w,
          "\n    books_usable = # of 9 books where the FIXED rule passes the 3 usability tests (DD<=50%, >50% of 6m windows up, profitable ex best window)")
    print("    buy&hold books usable:", int(det[(det.side == 'buy&hold') & (det.window == w)].usable_fixed.sum()), "of 9")
    print(g.head(15).round(3).to_string(index=False))
    print("  by average Sharpe:")
    print(g.sort_values("sharpe", ascending=False).head(10).round(3).to_string(index=False))
    for _, r in g.head(5).iterrows():
        st = [s for s in STOPS if s[0] == r.stop][0]
        print(f"   RULE {r.ind}+{r.stop}: {IND[r.ind][2].format(IND[r.ind][1][0])} + {st[4]}; after a stop stay flat until the indicator turns off and on again.")

    # ---------------- (4) robustness of the ranking
    print("\n(4) DOES THE RANKING PERSIST?  Spearman rank correlation, 2020-09..2021-12 vs 2022-01..2026-12")
    def rc(df, keys, col="sharpe"):
        p = df.groupby(keys + ["window"])[col].mean().unstack("window")
        r = spearmanr(p["2020-09..2021-12"], p["2022-01..2026-12"])
        return r.correlation, r.pvalue, len(p)
    LF = det[det.side == "long/flat"]
    for nm, df, keys in (("17 indicators (std params, mean of 9 books)", LF[LF.pset == "std"], ["ind"]),
                         ("51 indicator x params (mean of 9 books)", LF, ["ind", "pset"]),
                         ("51 x long/short", det[det.side == "long/short"], ["ind", "pset"]),
                         ("204 indicator x stop combos", det[det.side == "long/flat+stop"], ["ind", "stop"]),
                         ("12 stop overlays (mean of 153 cases)", det[det.side == "long/flat+stop"], ["stop"])):
        for col in ("sharpe", "cagr"):
            c, p, n = rc(df, keys, col)
            print(f"   {nm:48s} by {col:6s}: rho = {c:+.2f} (p = {p:.2f}, n = {n})")
    per = []
    for b in BOOKD:
        c, p, n = rc(LF[(LF.pset == "std") & (LF.book == b)], ["ind"])
        per.append(c); print(f"   within book {b:10s}: rho = {c:+.2f}")
    print(f"   mean within-book rho = {np.mean(per):+.2f}")
    p = LF[LF.pset == "std"].groupby(["ind", "window"]).sharpe.mean().unstack("window")
    p["rank_2020_21"] = p["2020-09..2021-12"].rank(ascending=False); p["rank_2022_26"] = p["2022-01..2026-12"].rank(ascending=False)
    print(p.sort_values("rank_2020_21").round(2).to_string())
    # excess over buy&hold of the same book
    LFx = LF.copy(); LFx["x_sharpe"] = LFx.sharpe.values - bhd.sharpe.reindex(pd.MultiIndex.from_frame(LFx[["window", "book"]])).values
    c, p_, n = rc(LFx[LFx.pset == "std"], ["ind"], "x_sharpe"); print(f"   (identical by construction to Sharpe rank when averaged over the same books: rho excess-Sharpe = {c:+.2f})")
    # rolling yearly rank persistence
    yr = []
    Xs, Cs = lo; m = (Cs.lev_mode == "fix") & (Cs.pset == "std")
    for y in range(2021, 2027):
        mm = dates.year == y
        sh = Xs[m.values][:, mm].astype(float); sh = sh.mean(1) / np.maximum(sh.std(1), 1e-12) * np.sqrt(365)
        yr.append(pd.Series(sh, index=pd.MultiIndex.from_frame(Cs[m][["ind", "book"]])).groupby("ind").mean().rename(y))
    yr = pd.concat(yr, axis=1)
    print("\n   yearly mean Sharpe (9 books) per indicator, std params long/flat:"); print(yr.round(2).to_string())
    print("   year-to-next-year rank correlation of the 17 indicators:", {f"{a}->{a+1}": round(spearmanr(yr[a], yr[a + 1]).correlation, 2) for a in range(2021, 2026)})
    print("   best indicator each year:", yr.idxmax().to_dict())

    # ---------------- walk-forward
    g, ceil = wf.run_spaces(["INDLO", "INDLS", "INDSTOP"], out_csv="results_ind.csv", pooled="IND_ALL")
    g.to_csv("results_ind_summary.csv", index=False); ceil.to_csv("results_ind_ceiling.csv", index=False)
    print("\nWALK-FORWARD: selection rules", len(g), " usable in all 3 setups:", int(g.usable_all3.sum()))
    print(g.head(12).round(3).to_string(index=False))
    print("usable rules:"); print(g[g.usable_all3].round(3).to_string(index=False))
    print(ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
    for _, r in ceil.iterrows(): print(" ceil desc", r.family, ":", r.desc_dd50)


if __name__ == "__main__":
    main()
