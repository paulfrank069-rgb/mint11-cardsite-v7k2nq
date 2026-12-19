"""Walk-forward evaluation + diagnostics for the `switch` extension (run after x_switch.py)."""
import collections, sys
import numpy as np, pandas as pd
import engine as E, wf, x_switch as S

pd.set_option("display.width", 260); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 400)
FAMS = ["SWITCHA", "SWITCHB", "SWITCH4H"]
POOL = "SWITCH_ALL"
S22 = pd.Timestamp("2022-01-01")


def summarize(res):
    return res.groupby(["space", "selector"]).agg(usable_all3=("usable", "all"), min_cagr=("cagr", "min"), mean_cagr=("cagr", "mean"),
        max_mdd=("mdd_fullspan", "max"), max_mdd_win=("mdd", "max"), min_sharpe=("sharpe", "min"), min_winpos=("win_pos", "min"),
        min_exbest=("ex_best", "min"), is_cagr=("is_cagr", "mean"), is_mdd=("is_mdd", "mean")).reset_index().sort_values("min_cagr", ascending=False)


def held(B, rb):
    """Base weights actually earning on bar t: B sampled on rebalance bars, executed next bar, earning from the bar after."""
    H = pd.DataFrame(B).where(pd.Series(rb), np.nan).ffill().fillna(0.0).shift(2).fillna(0.0).values
    return H


def hit_stats(D, B, rebal, bpd, start, end=None):
    code = "D4H" if (bpd > 1 and rebal == "D") else rebal
    rb = E.rebal_mask(D["dates"], code)
    H = held(B, rb); R = D["R"].values; P = D["P"].ffill().values
    m = np.asarray(D["dates"] >= start)
    if end is not None:
        m &= np.asarray(D["dates"] < end)
    out = {}
    act = (H != 0) & (R != 0) & m[:, None]
    for nm, a in (("all", act), ("long", act & (H > 0)), ("short", act & (H < 0))):
        out[f"bar_hit_{nm}"] = (np.sign(H[a]) == np.sign(R[a])).mean() if a.any() else np.nan
        out[f"n_{nm}"] = int(a.sum())
        out[f"bar_bps_{nm}"] = (np.sign(H[a]) * R[a]).mean() * 1e4 if a.any() else np.nan
    elig = (D["P"].notna().values) & (R != 0) & m[:, None]
    out["base_up_share"] = (R[elig] > 0).mean()
    # holding-period hit: sign of the return from one execution bar to the next
    ex = np.where(rb)[0] + 1
    ex = ex[ex < len(R)]
    hp = []
    for a, b in zip(ex[:-1], ex[1:]):
        if not m[a] or a + 1 >= len(R):
            continue
        w = H[a + 1]
        for j in np.where(w != 0)[0]:
            pr = P[b, j] / P[a, j] - 1
            if pr != 0 and np.isfinite(pr):
                hp.append((np.sign(w[j]), np.sign(w[j]) == np.sign(pr), np.sign(w[j]) * pr))
    hp = np.array(hp, dtype=float) if hp else np.zeros((0, 3))
    for nm, sel in (("all", slice(None)), ("long", hp[:, 0] > 0), ("short", hp[:, 0] < 0)):
        x = hp[sel]
        out[f"period_hit_{nm}"] = x[:, 1].mean() if len(x) else np.nan
        out[f"period_n_{nm}"] = len(x)
        out[f"period_avgret_{nm}"] = x[:, 2].mean() if len(x) else np.nan
    return out


def main():
    g, ceil = wf.run_spaces(FAMS, out_csv="results_switch.csv", pooled=POOL)
    g.to_csv("results_switch_summary.csv", index=False)
    ceil.to_csv("results_switch_ceiling.csv", index=False)
    print("\n=== WALK-FORWARD SUMMARY (OOS 2020-09-01..), top 12 ===")
    print(g.head(12).round(3).to_string(index=False))
    print("usable_all3:", int(g.usable_all3.sum()), "of", len(g))
    print(g[g.usable_all3].round(3).to_string(index=False))
    print("\n=== HINDSIGHT CEILING (2020-09-01..) ===")
    print(ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
    for _, r in ceil.iterrows():
        print(" ", r.family, "->", r.desc_dd50)

    # ---- own pass to keep picks / series -------------------------------------------------------------
    D = E.load(); dates = D["dates"]
    X, CFG = wf.load_fams(FAMS)
    spaces = {f: [f] for f in FAMS}; spaces[POOL] = FAMS
    cache, series, picks, rows22 = {}, {}, {}, []
    for sp, fl in spaces.items():
        for su in wf.SETUPS:
            for s, (r, pk) in wf.walk(X, CFG, dates, fl, su, cache).items():
                series[(sp, s, su)] = r; picks[(sp, s, su)] = pk
                rows22.append(dict(space=sp, selector=s, setup=su, **wf.evaluate(r, pk, dates, start=S22)))
    res22 = pd.DataFrame(rows22); res22.to_csv("results_switch_2022.csv", index=False)
    g22 = summarize(res22); g22.to_csv("results_switch_2022_summary.csv", index=False)
    print("\n=== SAME RULES, OOS FROM 2022-01-01 ONLY, top 12 ===")
    print(g22.head(12).round(3).to_string(index=False))
    print("usable_all3 (2022+):", int(g22.usable_all3.sum()), "of", len(g22), "| rules with min_cagr>0:", int((g22.min_cagr > 0).sum()),
          "| median min_cagr:", round(g22.min_cagr.median(), 3), "(full window median:", round(g.min_cagr.median(), 3), ")")
    a22 = dates.get_loc(S22)
    print("\n=== HINDSIGHT CEILING 2022-01-01.. ===")
    for f in FAMS:
        cg, md, sh = wf.train_metrics(X[f], a22, len(dates))
        ok = md <= 0.5; i = int(np.argmax(np.where(ok, cg, -9)))
        print(f"  {f}: best cagr with DD<=50%: {cg[i]:.3f} (mdd {md[i]:.3f}); best any: {cg.max():.3f}; n>=7.9: {(cg >= 7.9).sum()}; "
              f"n>=7.9&dd50: {(ok & (cg >= 7.9)).sum()}; max sharpe {sh.max():.2f}; share of configs with cagr>0: {(cg > 0).mean():.3f}\n     {CFG[f].desc[i]}")
    a20 = dates.get_loc(wf.COMMON_START)
    print("\n=== share of configs profitable / median CAGR by mode (hindsight, not selectable) ===")
    for f in FAMS:
        c20 = wf.train_metrics(X[f], a20, len(dates)); c22 = wf.train_metrics(X[f], a22, len(dates))
        t = CFG[f].assign(cagr20=c20[0], mdd20=c20[1], cagr22=c22[0], mdd22=c22[1])
        print(t.groupby(["family", "mode"]).agg(n=("cagr20", "size"), med_cagr20=("cagr20", "median"), pos20=("cagr20", lambda x: (x > 0).mean()),
              med_cagr22=("cagr22", "median"), pos22=("cagr22", lambda x: (x > 0).mean()), max22=("cagr22", "max")).round(3).to_string())
        if f != "SWITCH4H":
            print(t[t.lev == "fixed 1x"].groupby(["universe", "mode"]).agg(med_cagr20=("cagr20", "median"), med_cagr22=("cagr22", "median"),
                  pos22=("cagr22", lambda x: (x > 0).mean())).round(3).to_string())

    # ---- per-year table for headline rules ---------------------------------------------------------------
    res = pd.read_csv("results_switch.csv")
    CA = pd.concat([CFG[f] for f in FAMS], ignore_index=True)
    offs = {f: o for f, o in zip(FAMS, np.cumsum([0] + [len(CFG[f]) for f in FAMS]))}

    def cfg_of(sp, i):
        return CA.iloc[i] if sp == POOL else CFG[sp].iloc[i]

    us = g[g.usable_all3]
    best_usable = (us.iloc[0].space, us.iloc[0].selector) if len(us) else None
    top_min = (g.iloc[0].space, g.iloc[0].selector)
    D4 = E.load_4h()
    for label, key in (("BEST USABLE RULE", best_usable), ("TOP RULE BY min_cagr", top_min)):
        print(f"\n=== {label}: {key} ===")
        if key is None:
            print("  none usable"); continue
        sp, sel = key
        ycols = [c for c in res.columns if c.startswith("y2")]
        print(res[(res.space == sp) & (res.selector == sel)][["setup", "cagr", "mdd", "mdd_fullspan", "sharpe", "win_pos", "ex_best", "is_cagr", "is_mdd"] + ycols].round(3).to_string(index=False))
        print(" from 2022:"); print(res22[(res22.space == sp) & (res22.selector == sel)][["setup", "cagr", "mdd", "sharpe", "win_pos", "ex_best"]].round(3).to_string(index=False))
        for su in wf.SETUPS:
            pk = picks[(sp, sel, su)]
            tot = collections.Counter(); days = 0; lng = sht = 0.0; ncash = 0
            for p in pk:
                if pd.Timestamp(p["test_start"]) < wf.COMMON_START:
                    continue
                t0, t1 = pd.Timestamp(p["test_start"]), pd.Timestamp(p["test_end"])
                nd = (t1 - t0).days + 1; days += nd
                if not p["idx"]:
                    ncash += nd; continue
                for i in p["idx"]:
                    row = cfg_of(sp, i)
                    Du, B = S.base_signal(row, D4=D4)
                    bpd = 6 if row["family"] == "SWITCH4H" else 1
                    rb = E.rebal_mask(Du["dates"], "D4H" if (bpd > 1 and row["rebal"] == "D") else row["rebal"])
                    H = pd.DataFrame(held(B, rb), index=Du["dates"], columns=Du["assets"])
                    Hw = H[(H.index >= t0) & (H.index < t1 + pd.Timedelta(days=1))]
                    w = nd / len(Hw) / len(p["idx"])
                    lng += Hw.clip(lower=0).values.sum() * w; sht += (-Hw.clip(upper=0)).values.sum() * w
                    for c in Hw.columns:
                        tot[(c, "L")] += Hw[c].clip(lower=0).sum() * w; tot[(c, "S")] += (-Hw[c].clip(upper=0)).sum() * w
            print(f"  [{su}] share of base capital-days: long {lng / days:.3f}  short {sht / days:.3f}  cash {1 - (lng + sht) / days:.3f}  (windows fully in cash: {ncash / days:.3f})")
            print("        top holdings (share of capital-days): " + ", ".join(f"{c}-{d} {v / days:.3f}" for (c, d), v in tot.most_common(8)))
            last = pk[-1]
            print(f"        most recent window {last['test_start']}..{last['test_end']} oos_ret {last['oos_ret']:.3f} is_cagr {last['is_cagr']:.3f} picks {len(last['idx'])}:")
            for i in last["idx"][:3]:
                print("           ", cfg_of(sp, i)["desc"])

    # ---- most-picked config / base signal and its directional hit rate ---------------------------------------
    cnt = collections.Counter(); cntb = collections.Counter()
    for (sp, sel, su), pk in picks.items():
        if sp != POOL:
            continue
        for p in pk:
            if pd.Timestamp(p["test_start"]) < wf.COMMON_START:
                continue
            for i in p["idx"]:
                cnt[i] += 1.0 / len(p["idx"])
                r = CA.iloc[i]; cntb[(r.family, r.universe, r.score, r["mode"], int(r.topk))] += 1.0 / len(p["idx"])
    print("\n=== MOST-PICKED (pooled space, all selectors x setups, OOS windows; weight 1/len(blend)) ===")
    print("picks by mode:", dict(pd.Series({k: v for k, v in cntb.items()}).groupby(level=3).sum().round(1)))
    print("picks by universe:", dict(pd.Series({k: v for k, v in cntb.items()}).groupby(level=1).sum().round(1)))
    print("picks by family:", dict(pd.Series({k: v for k, v in cntb.items()}).groupby(level=0).sum().round(1)))
    print("top base signals:", [(k, round(v, 1)) for k, v in cntb.most_common(5)])
    todo = [("most-picked config", CA.iloc[cnt.most_common(1)[0][0]])]
    if best_usable:
        c2 = collections.Counter()
        for su in wf.SETUPS:
            for p in picks[(best_usable[0], best_usable[1], su)]:
                if pd.Timestamp(p["test_start"]) >= wf.COMMON_START:
                    for i in p["idx"]:
                        c2[i] += 1.0 / len(p["idx"])
        if c2:
            todo.append((f"most-picked by best usable rule {best_usable}", cfg_of(best_usable[0], c2.most_common(1)[0][0])))
    for label, row in todo:
        Du, B = S.base_signal(row, D4=D4); bpd = 6 if row["family"] == "SWITCH4H" else 1
        print(f"\n--- {label}: {row['desc']}")
        for nm, st in (("2020-09..", wf.COMMON_START), ("2022-01..", S22)):
            h = hit_stats(Du, B, row["rebal"], bpd, st)
            print(f"   {nm}: " + "  ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in h.items()))

    # ---- hit rate across ALL daily base signals (how 'correct' is the selection in general) -------------------
    rows = []
    for u in S.UNIVERSES:
        Du = E.load(universe=S.UNIVERSES[u])
        for kind in S.SCORES:
            for mode in S.MODES_A + S.MODES_B:
                for K in S.KS:
                    B = S.build(Du["P"], kind, mode, K)
                    for rb in ("D", "W0"):
                        for nm, st in (("2020", wf.COMMON_START), ("2022", S22)):
                            h = hit_stats(Du, B, rb, 1, st)
                            rows.append(dict(universe=u, score=kind, mode=mode, topk=K, rebal=rb, start=nm, **h))
    hr = pd.DataFrame(rows); hr.to_csv("results_switch_hitrate.csv", index=False)
    print("\n=== directional hit rate over all 684 daily base signals (median across signals) ===")
    print(hr.groupby(["start", "rebal", "mode"]).agg(bar_hit=("bar_hit_all", "median"), bar_hit_max=("bar_hit_all", "max"), bar_bps=("bar_bps_all", "median"),
          period_hit=("period_hit_all", "median"), period_hit_max=("period_hit_all", "max"), period_avgret=("period_avgret_all", "median"),
          base_up=("base_up_share", "median")).round(4).to_string())
    print(hr.groupby(["start", "universe", "mode"]).agg(bar_hit=("bar_hit_all", "median"), bar_bps=("bar_bps_all", "median"),
          hit_long=("bar_hit_long", "median"), hit_short=("bar_hit_short", "median"), base_up=("base_up_share", "median")).round(4).to_string())


if __name__ == "__main__":
    main()
