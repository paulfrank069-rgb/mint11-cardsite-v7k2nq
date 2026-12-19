"""Walk-forward for the `lev` extension + intrabar-liquidation re-statement of the top rules + per-leverage-cap table."""
import numpy as np, pandas as pd
import engine as E, wf
SP = "/tmp/claude-0/s/116613119492/scratchpad/lev"
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 300); pd.set_option("display.max_columns", 40)
dates = E.load()["dates"]
A = dates.get_loc(wf.COMMON_START)


def restate(X, W, CFG, fl, setup, sel_picks, thr):
    """Re-stitch the SAME picks; a picked sub-book is wiped at the first day in the test window whose worst intrabar move <= thr."""
    offs = np.cumsum([0] + [X[f].shape[0] for f in fl])
    gross = np.concatenate([CFG[f]["avg_gross"].values for f in fl])
    r_all = np.zeros(len(dates)); ev = []; prev = None; cross = 0
    for p in sel_picks:
        b, c = dates.get_loc(p["test_start"]), dates.get_loc(p["test_end"]) + 1
        idx = p["idx"]; r = np.zeros(c - b); wm = np.zeros(c - b)
        for i in idx:
            fi = np.searchsorted(offs, i, side="right") - 1; f = fl[fi]; k = i - offs[fi]
            ri = X[f][k, b:c].astype(np.float64).copy(); wi = W[f][k, b:c]
            # only while the book is alive under close-only rules
            alive = np.cumsum(ri <= -1.0) == 0
            hit = np.where((wi <= thr) & alive)[0]
            wm += wi / len(idx)
            if len(hit):
                d = hit[0]; ri[d] = -1.0; ri[d + 1:] = 0.0
                ev.append((str(dates[b + d].date()), f, int(k), len(idx), round(float(wi[d]), 3)))
            r += ri / len(idx)
        cross += int((wm <= thr).sum())
        key = tuple(idx)
        if prev is not None and key != prev:
            g_old = gross[list(prev)].mean() if len(prev) else 0; g_new = gross[idx].mean() if len(idx) else 0
            r[0] = (1 + r[0]) * (1 - E.FEE * (g_old + g_new)) - 1
        prev = key; r_all[b:c] = r
    return r_all, ev, cross


def walk_all(X, CFG, spaces):
    cache, rows, P, S = {}, [], {}, {}
    for sp, fl in spaces.items():
        for su in wf.SETUPS:
            for s, (r, pk) in wf.walk(X, CFG, dates, fl, su, cache).items():
                rows.append(dict(space=sp, selector=s, setup=su, **wf.evaluate(r, pk, dates)))
                P[(sp, s, su)] = pk; S[(sp, s, su)] = r
    res = pd.DataFrame(rows)
    g = res.groupby(["space", "selector"]).agg(usable_all3=("usable", "all"), min_cagr=("cagr", "min"), mean_cagr=("cagr", "mean"),
        max_mdd=("mdd_fullspan", "max"), min_sharpe=("sharpe", "min"), max_sharpe=("sharpe", "max"), min_winpos=("win_pos", "min"), min_exbest=("ex_best", "min"),
        is_cagr=("is_cagr", "mean"), is_mdd=("is_mdd", "mean")).reset_index().sort_values("min_cagr", ascending=False)
    return g, P, S


def ib_restate_rule(X, W, CFG, spaces, P, sp, sel):
    out = {}
    for thr in (-0.8, -0.5):
        cg, md, evs, cr = [], [], [], 0
        for su in wf.SETUPS:
            pk = P[(sp, sel, su)]
            r, ev, c = restate(X, W, CFG, spaces[sp], su, pk, thr)
            st = wf.evaluate(r, pk, dates)
            cg.append(st["cagr"]); md.append(max(st["mdd"], st["mdd_fullspan"]))
            evs += [e + (su,) for e in ev if pd.Timestamp(e[0]) >= wf.COMMON_START]; cr += c
        out[thr] = dict(min_cagr=min(cg), max_mdd=max(md), n_events=len(evs), cross_days=cr, events=sorted(evs))
    return out


def fresh_ceiling(X, W, cfg, mask, thr=None):
    """hindsight: best fixed config over 2020-09-01..end, started fresh on 2020-09-01; optional intrabar wipe."""
    Xs = X[mask, A:].astype(np.float64).copy()
    if thr is not None:
        hit = W[mask, A:] <= thr
        first = np.where(hit.any(1), hit.argmax(1), Xs.shape[1])
        for c in np.where(hit.any(1))[0]:
            Xs[c, first[c]] = -1.0; Xs[c, first[c] + 1:] = 0.0
    eq = np.cumprod(1 + Xs, 1)
    yrs = Xs.shape[1] / 365.0
    cg = np.where(eq[:, -1] > 0, np.maximum(eq[:, -1], 1e-300) ** (1 / yrs) - 1, -1.0)
    pk = np.maximum(np.maximum.accumulate(eq, 1), 1.0)
    md = (1 - eq / pk).max(1)
    ok = md <= 0.5
    i = int(np.argmax(np.where(ok, cg, -9))); j = int(np.argmax(cg))
    d = cfg[mask].desc.values
    return dict(best_dd50=cg[i], its_mdd=md[i], desc_dd50=d[i], best_any=cg[j], its_mdd_any=md[j], n790=int((cg >= 7.9).sum()),
                n790_dd50=int((ok & (cg >= 7.9)).sum()), n_wiped=int((cg <= -0.999).sum()), n=int(mask.sum()))


if __name__ == "__main__":
    g0, ceil0 = wf.run_spaces(["LEVH4", "LEVLS"], out_csv="results_lev.csv", pooled="LEV_ALL")
    print("=== official run_spaces (close-only ruin) ===")
    print("rules:", len(g0), "usable:", int(g0.usable_all3.sum()))
    print(g0.head(12).round(3).to_string(index=False))
    print(ceil0.drop(columns="desc_dd50").round(3).to_string(index=False)); print(ceil0.desc_dd50.to_string())

    X, CFG = wf.load_fams(["LEVH4", "LEVLS"])
    W = {f: np.load(f"{SP}/{f}_worst.npy") for f in X}
    spaces = {"LEVH4": ["LEVH4"], "LEVLS": ["LEVLS"], "LEV_ALL": ["LEVH4", "LEVLS"]}
    g, P, S = walk_all(X, CFG, spaces)
    assert np.allclose(g.min_cagr.values, g0.min_cagr.values)
    print("max per-setup OOS sharpe over all rules:", g.max_sharpe.max().round(2))
    top = pd.concat([g[g.usable_all3].head(5), g.head(5)]).drop_duplicates(["space", "selector"])
    print("\n=== intrabar re-statement of top rules (same picks; sub-book wiped at first intrabar loss >= thr inside its test window) ===")
    rows = []
    for _, t in top.iterrows():
        o = ib_restate_rule(X, W, CFG, spaces, P, t.space, t.selector)
        n1 = [e for e in o[-0.8]["events"]]
        rows.append(dict(space=t.space, selector=t.selector, usable=t.usable_all3, close_min_cagr=t.min_cagr, close_max_mdd=t.max_mdd,
                         ev80=o[-0.8]["n_events"], ib80_min_cagr=o[-0.8]["min_cagr"], ib80_max_mdd=o[-0.8]["max_mdd"],
                         ev50=o[-0.5]["n_events"], ib50_min_cagr=o[-0.5]["min_cagr"], ib50_max_mdd=o[-0.5]["max_mdd"],
                         first80=(n1[0][0] if n1 else ""), first50=(o[-0.5]["events"][0][0] if o[-0.5]["events"] else ""),
                         single_pick=not t.selector.startswith("top")))
        print(t.space, t.selector, "80%:", o[-0.8]["events"][:8], "| 50%:", o[-0.5]["events"][:8])
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    # most recent picks of the best usable rule
    if g.usable_all3.any():
        b = g[g.usable_all3].iloc[0]
        for su in wf.SETUPS:
            pk = P[(b.space, b.selector, su)][-1]
            offs = np.cumsum([0] + [X[f].shape[0] for f in spaces[b.space]])
            print("best usable", b.space, b.selector, su, pk["test_start"], "n picks", len(pk["idx"]))
            for i in pk["idx"][:3]:
                fi = np.searchsorted(offs, i, side="right") - 1
                print("    ", CFG[spaces[b.space][fi]].desc[i - offs[fi]])

    print("\n=== by leverage cap (configs with lev_cap <= cap), pooled long-only + long/short ===")
    tab = []
    for cap in (3, 5, 10, 20):
        Xc, Wc, Cc, Xi = {}, {}, {}, {}
        for f in X:
            m = (CFG[f].lev_cap <= cap).values
            Xc[f] = np.ascontiguousarray(X[f][m]); Wc[f] = W[f][m]; Cc[f] = CFG[f][m].reset_index(drop=True)
        spc = {"ALL": ["LEVH4", "LEVLS"]}
        gc, Pc, _ = walk_all(Xc, Cc, spc)
        row = dict(cap=cap, n_cfg=sum(len(c) for c in Cc.values()), n_usable=int(gc.usable_all3.sum()))
        if gc.usable_all3.any():
            b = gc[gc.usable_all3].iloc[0]
            o = ib_restate_rule(Xc, Wc, Cc, spc, Pc, "ALL", b.selector)
            row.update(best_usable=b.selector, oos_cagr=b.min_cagr, oos_mdd=b.max_mdd, ib80_events=o[-0.8]["n_events"], ib80_cagr=o[-0.8]["min_cagr"],
                       ib80_mdd=o[-0.8]["max_mdd"], ib50_events=o[-0.5]["n_events"], ib50_cagr=o[-0.5]["min_cagr"])
        b = gc.iloc[0]
        o = ib_restate_rule(Xc, Wc, Cc, spc, Pc, "ALL", b.selector)
        row.update(top_any=b.selector, top_any_cagr=b.min_cagr, top_any_mdd=b.max_mdd, top_any_ib80_ev=o[-0.8]["n_events"], top_any_ib80_cagr=o[-0.8]["min_cagr"])
        # intrabar-aware selection: walk on the IB matrices (dead forever after an 80% intrabar loss)
        Xib, Cib = {}, {}
        for f in X:
            m = (CFG[f].lev_cap <= cap).values
            xi = np.load(f"{E.OUT}/{f}IB_rets.npy"); wf.liquidate(xi, -0.9)
            Xib[f] = np.ascontiguousarray(xi[m]); Cib[f] = Cc[f]
        gi, _, _ = walk_all(Xib, Cib, spc)
        row.update(ibsel_n_usable=int(gi.usable_all3.sum()))
        if gi.usable_all3.any():
            b = gi[gi.usable_all3].iloc[0]; row.update(ibsel_best=b.selector, ibsel_cagr=b.min_cagr, ibsel_mdd=b.max_mdd)
        row.update(ibsel_top_any=gi.iloc[0].selector, ibsel_top_any_cagr=gi.iloc[0].min_cagr, ibsel_top_any_mdd=gi.iloc[0].max_mdd)
        # hindsight ceilings
        Xa = np.concatenate([Xc[f] for f in Xc]); Wa = np.concatenate([Wc[f] for f in Wc]); Ca = pd.concat([Cc[f] for f in Cc], ignore_index=True)
        allm = np.ones(len(Ca), bool)
        for nm, thr in (("close", None), ("ib80", -0.8), ("ib50", -0.5)):
            c = fresh_ceiling(Xa, Wa, Ca, allm, thr)
            row.update({f"ceil_{nm}_dd50": c["best_dd50"], f"ceil_{nm}_mdd": c["its_mdd"], f"ceil_{nm}_any": c["best_any"], f"ceil_{nm}_any_mdd": c["its_mdd_any"],
                        f"n790_{nm}": c["n790"], f"n790dd50_{nm}": c["n790_dd50"], f"wiped_{nm}": c["n_wiped"], f"desc_{nm}": c["desc_dd50"]})
        tab.append(row)
    tab = pd.DataFrame(tab)
    tab.to_csv("results_lev_bycap.csv", index=False)
    print(tab.drop(columns=[c for c in tab if c.startswith("desc_")]).round(3).T.to_string())
    for c in [c for c in tab if c.startswith("desc_")]:
        print(c); print(tab[["cap", c]].to_string(index=False, header=False))
