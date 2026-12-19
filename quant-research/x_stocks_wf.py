"""Walk-forward + diagnostics for the `stocks` extension."""
import numpy as np, pandas as pd
import engine as E, wf
import x_stocks as S

pd.set_option("display.width", 260); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 200)
g, ceil = wf.run_spaces(["STKROT", "STKLS"], out_csv="results_stocks.csv", pooled="STK_ALL")
g.to_csv("results_stocks_summary.csv", index=False); ceil.to_csv("results_stocks_ceiling.csv", index=False)
print("== MAIN: all universes pooled =="); print("rules:", len(g), "usable_all3:", int(g.usable_all3.sum()))
print(g.head(12).round(3).to_string(index=False))
print("usable rows:"); print(g[g.usable_all3].round(3).to_string(index=False))
print(ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False)); print(ceil[["family", "desc_dd50"]].to_string(index=False))

dates = E.load()["dates"]
X, CFG = wf.load_fams(["STKROT", "STKLS"])
# --- sub-universe spaces (walk-forward restricted to configs of one universe; NOLEV = rule-compliant, no leveraged ETFs)
subs = {u: [u] for u in S.UNIS}
subs["NOLEV"] = ["stk", "stk_etf", "all_nolev"]
rows, keep, cl = [], {}, []
a0, b0 = dates.get_loc(wf.COMMON_START), len(dates)
for sn, us in subs.items():
    Xs, Cs = {}, {}
    for f in X:
        m = CFG[f].universe.isin(us).values
        Xs[f + "_" + sn] = np.ascontiguousarray(X[f][m]); Cs[f + "_" + sn] = CFG[f][m].reset_index(drop=True)
    for sp, fl in list({k: [k] for k in Xs}.items()) + [("POOL_" + sn, list(Xs))]:
        cache = {}
        for su in wf.SETUPS:
            for s, (r, pk) in wf.walk(Xs, Cs, dates, fl, su, cache).items():
                rows.append(dict(space=sp, selector=s, setup=su, **wf.evaluate(r, pk, dates)))
                keep[(sp, s, su)] = (r, pk, pd.concat([Cs[f] for f in fl], ignore_index=True))
    for f in Xs:
        cg, md, sh = wf.train_metrics(Xs[f], a0, b0)
        ok = md <= 0.5; i = int(np.argmax(np.where(ok, cg, -9))); j = int(np.argmax(cg))
        cl.append(dict(family=f, n=len(cg), hs_cagr_dd50=cg[i], its_mdd=md[i], hs_cagr_any=cg[j], its_mdd_any=md[j],
                       n_ge_790=int((cg >= 7.9).sum()), n_ge_790_dd50=int((ok & (cg >= 7.9)).sum()), max_sharpe=sh.max(), desc_dd50=Cs[f].desc[i]))
res = pd.DataFrame(rows); res.to_csv("results_stocks_sub.csv", index=False)
gs = res.groupby(["space", "selector"]).agg(usable_all3=("usable", "all"), min_cagr=("cagr", "min"), mean_cagr=("cagr", "mean"),
    max_mdd=("mdd_fullspan", "max"), min_sharpe=("sharpe", "min"), min_winpos=("win_pos", "min"), min_exbest=("ex_best", "min"),
    is_cagr=("is_cagr", "mean")).reset_index().sort_values("min_cagr", ascending=False)
gs.to_csv("results_stocks_sub_summary.csv", index=False)
print("\n== SUB-UNIVERSE spaces: usable counts =="); print(gs.groupby("space").agg(n=("usable_all3", "size"), usable=("usable_all3", "sum"),
      best_usable_min_cagr=("min_cagr", lambda x: x[gs.loc[x.index, "usable_all3"]].max()), best_any_min_cagr=("min_cagr", "max")).round(3).to_string())
for sp in ["POOL_NOLEV", "POOL_all_lev", "POOL_stk", "POOL_stk_etf", "POOL_all_nolev"]:
    print(f"\n-- top of {sp}"); print(gs[gs.space == sp].head(6).round(3).to_string(index=False))
print("\nall usable sub rows:"); print(gs[gs.usable_all3].round(3).to_string(index=False))
cl = pd.DataFrame(cl); cl.to_csv("results_stocks_sub_ceiling.csv", index=False)
print("\n== hindsight ceiling by universe =="); print(cl.drop(columns=["desc_dd50"]).round(3).to_string(index=False)); print(cl[["family", "desc_dd50"]].to_string(index=False))

# --- period split + what the picks hold, for the best usable rule in the main pooled space and NOLEV pool
def split(r):
    out = {}
    for nm, lo, hi in (("2020-09..2021-12", "2020-09-01", "2021-12-31"), ("2022-01..2026-12", "2022-01-01", "2026-12-17")):
        m = (dates >= lo) & (dates <= hi); st = E.stats(r[m])
        out[nm] = f"cagr {st['cagr']:.3f} mdd {st['mdd']:.3f} sharpe {st['sharpe']:.2f}"
    return out
def show(sp, n=3):
    t = gs[(gs.space == sp)]
    t = pd.concat([t[t.usable_all3].head(n), t.head(2)]).drop_duplicates()
    for _, row in t.iterrows():
        print(f"\n### {sp} / {row.selector}  usable={row.usable_all3} min_cagr={row.min_cagr:.3f}")
        for su in wf.SETUPS:
            r, pk, C = keep[(sp, row.selector, su)]
            print(su, split(r), {k: round(v, 3) for k, v in wf.evaluate(r, pk, dates).items() if k.startswith("y")})
            uni = pd.Series([C.universe[i] for p in pk if p["test_start"] >= "2020-09" for i in p["idx"]]).value_counts().to_dict()
            print("   universes of picked configs:", uni)
        r, pk, C = keep[(sp, row.selector, "R3")]
        for p in pk[-3:]:
            print("   R3", p["test_start"], "oos", round(p["oos_ret"], 3), "|", "; ".join(C.desc[i] for i in p["idx"][:3]), "..." if len(p["idx"]) > 3 else "")
for sp in ["POOL_NOLEV", "POOL_all_lev", "POOL_stk"]:
    show(sp)
pd.to_pickle(keep, f"{E.DATA}/stocks/wf_keep.pkl")

# --- pre-declared plain diagnostic, IN-SAMPLE, full period 2012-01-01..2026-12-17, stocks-only, top-5 by 120d momentum, monthly
D, U, d = S.load()
print("\n== IN-SAMPLE diagnostic 2012-2026 (stocks only, top 5 by 120d momentum, month-end, no skip) ==")
m = dates >= "2012-01-01"
for absf in (False, True):
    B = S.rot(D["P"], U["stk"], 120, False, 5, absf)
    r, meta = E.run_grid(D, B, levs=[("fix", 1, 1), ("fix", 2, 2), ("fix", 3, 3)], rebals=["ME"])
    for k, mt in enumerate(meta):
        st = E.stats(r[k][m].astype(float))
        print(f"absfilter={absf} {mt['lev']}: cagr {st['cagr']:.3f} mdd {st['mdd']:.3f} sharpe {st['sharpe']:.2f} | 2020-09+: ", {k2: round(v, 3) for k2, v in E.stats(r[k][dates >= '2020-09-01'].astype(float)).items() if k2 != 'total'})
B = np.zeros(D["R"].shape); B[:, [D["assets"].index(c) for c in U["stk"]]] = D["P"][U["stk"]].notna().values
B = B / np.maximum(B.sum(1, keepdims=True), 1)
r, meta = E.run_grid(D, B, levs=[("fix", 1, 1)], rebals=["ME"]); st = E.stats(r[0][m].astype(float))
print(f"benchmark equal-weight all listed stocks 1x monthly: cagr {st['cagr']:.3f} mdd {st['mdd']:.3f} sharpe {st['sharpe']:.2f}")
j = D["assets"].index("SPY"); st = E.stats(D["R"].values[m, j]); print(f"SPY buy&hold: cagr {st['cagr']:.3f} mdd {st['mdd']:.3f} sharpe {st['sharpe']:.2f}")
