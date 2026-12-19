"""Steps 1-3 evaluation: walk-forward per fee level, best usable rule per fee level, break-even fee, half-spread stress."""
import sys
import numpy as np, pandas as pd
import engine as E, wf

pd.set_option("display.width", 330); pd.set_option("display.max_rows", 400); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 330)
H1 = ["H1MOM", "H1REV", "H1SEAS"]
LEVELS = {"F00": 0.0, "F01": 0.0001, "F02": 0.0002, "F05": 0.0005, "F10": 0.001}
dates = E.load()["dates"]
m20 = dates >= wf.COMMON_START
m22 = dates >= pd.Timestamp("2022-01-01")


def fam(tag, f):
    return f if tag == "F10" else f"{tag}_{f}"


# ---------------------------------------------------------------- walk-forward tables per fee level
G, CEIL, RES = {}, {}, {}
for tag, fee in LEVELS.items():
    E.FEE = fee
    names = [fam(tag, f) for f in H1]
    g, ceil = wf.run_spaces(names, out_csv=f"results_fee_{tag}.csv", pooled=f"{tag}_ALL")
    res = pd.read_csv(f"results_fee_{tag}.csv")
    if tag in ("F00", "F02"):
        g2, ceil2 = wf.run_spaces([f"{tag}_M15"], out_csv=f"results_fee_{tag}_M15.csv")
        g = pd.concat([g, g2]).sort_values("min_cagr", ascending=False); ceil = pd.concat([ceil, ceil2])
        res = pd.concat([res, pd.read_csv(f"results_fee_{tag}_M15.csv")])
    G[tag], CEIL[tag], RES[tag] = g, ceil, res
    g.to_csv(f"results_fee_{tag}_summary.csv", index=False); ceil.to_csv(f"results_fee_{tag}_ceiling.csv", index=False)
    print(f"\n################ FEE {fee:.2%} ({tag})   selection rules: {len(g)}   usable_all3: {int(g.usable_all3.sum())}"
          f"   usable with min_cagr>=1.0: {int((g.usable_all3 & (g.min_cagr >= 1.0)).sum())}   >=7.9: {int((g.usable_all3 & (g.min_cagr >= 7.9)).sum())}")
    print("TOP 8 by min_cagr\n", g.head(8).round(3).to_string(index=False))
    print("TOP 8 USABLE\n", g[g.usable_all3].head(8).round(3).to_string(index=False))
    print("CEIL\n", ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
    print(ceil[["family", "desc_dd50"]].to_string(index=False))

# ---------------------------------------------------------------- min_cagr of every (space, selector) across fee levels
print("\n################ same selection rule across fee levels (min_cagr over the 3 setups; * = usable_all3)")
rows = {}
for tag, g in G.items():
    for _, r in g.iterrows():
        sp = r.space.replace(tag + "_", "")
        sp = "ALL" if sp in ("ALL", "H1_ALL") else sp
        rows.setdefault((sp, r.selector), {})[tag] = f"{r.min_cagr:7.3f}{'*' if r.usable_all3 else ' '}"
t = pd.DataFrame(rows).T.reindex(columns=list(LEVELS)).fillna("")
print(t.to_string())

# ---------------------------------------------------------------- best usable rule per fee level: detail
X, CFG = {}, {}


def load(names):
    miss = [n for n in names if n not in X]
    if miss:
        x, c = wf.load_fams(miss)
        X.update(x); CFG.update(c)
    for n in names:                       # the original 0.1% families lack the extra trade-stat columns: copy them (same grid order)
        if n in H1:
            load(["F05_" + n])
            for col in ("avg_hold_h", "turnover_1way_per_yr", "time_in_mkt", "half_spread"):
                CFG[n][col] = CFG["F05_" + n][col].values


def interp_matrix(f_base, tags_avail, fee_eff_per_cfg, idx):
    """Daily returns of configs idx of family f_base at per-config effective fee (piecewise-linear in fee between saved levels)."""
    lv = np.array([LEVELS[t] for t in tags_avail])
    out = np.zeros((len(idx), len(dates)))
    for k, i in enumerate(idx):
        fe = fee_eff_per_cfg[k]
        j = int(np.clip(np.searchsorted(lv, fe, side="right") - 1, 0, len(lv) - 2))
        a, b = X[fam(tags_avail[j], f_base)][i].astype(np.float64), X[fam(tags_avail[j + 1], f_base)][i].astype(np.float64)
        w = (fe - lv[j]) / (lv[j + 1] - lv[j])
        out[k] = a + w * (b - a)
    return np.maximum(out, -1.0)


def restitch(picks, fl_base, tags_avail, tag, fee_add_fn):
    """Re-stitch the SAME picks (chosen at fee level `tag`) with every pick's returns moved to fee + extra(cfg)."""
    cfg = pd.concat([CFG[fam(tag, f)] for f in fl_base], ignore_index=True)
    offs = np.cumsum([0] + [len(CFG[fam(tag, f)]) for f in fl_base])
    r = np.zeros(len(dates)); prev = None
    for p in picks:
        b, c = dates.get_loc(p["test_start"]), dates.get_loc(p["test_end"]) + 1
        idx = p["idx"]
        if idx:
            acc = np.zeros(c - b); fes = []
            for i in idx:
                fi = int(np.searchsorted(offs, i, side="right") - 1)
                fe = LEVELS[tag] + fee_add_fn(cfg.iloc[i]); fes.append(fe)
                acc += interp_matrix(fl_base[fi], tags_avail, [fe], [i - offs[fi]])[0, b:c] / len(idx)
            if prev is not None and tuple(idx) != prev:
                acc[0] = (1 + acc[0]) * (1 - np.mean(fes) * (cfg.avg_gross[list(prev)].mean() + cfg.avg_gross[idx].mean())) - 1 if len(prev) else acc[0]
            r[b:c] = acc
        prev = tuple(idx)
    return r


def detail(tag, space, selector):
    is_m15 = space.endswith("M15")
    fl_base = ["M15"] if is_m15 else (H1 if space.endswith("ALL") else [space.replace(tag + "_", "")])
    tags_avail = ["F00", "F02"] if is_m15 else list(LEVELS)
    for t_ in tags_avail:
        load([fam(t_, f) for f in fl_base])
    fl = [fam(tag, f) for f in fl_base]
    cfg = pd.concat([CFG[f] for f in fl], ignore_index=True)
    E.FEE = LEVELS[tag]
    res = RES[tag]; rr = res[(res.space == space) & (res.selector == selector)].set_index("setup")
    print(f"\n=== fee {LEVELS[tag]:.2%}: {space} / {selector}")
    ycols = [c for c in rr.columns if c.startswith("y2")]
    print(rr[["cagr", "mdd", "mdd_fullspan", "sharpe", "win_pos", "ex_best", "is_cagr", "is_mdd"] + ycols].round(3).to_string())
    worst = rr.cagr.idxmin()
    out = {}
    for su in wf.SETUPS:
        r, pk = wf.walk(X, CFG, dates, fl, su, {})[selector]
        s22 = E.stats(r[m22])
        pks = [p for p in pk if pd.Timestamp(p["test_start"]) >= wf.COMMON_START]
        def avg(col, wgt=None):
            v = []
            for p in pks:
                if p["idx"]:
                    x = cfg[col].values[p["idx"]]
                    v.append(np.mean(x * (cfg[wgt].values[p["idx"]] if wgt else 1.0)))
                else:
                    v.append(0.0)
            return float(np.mean(v))
        # break-even with the picks held fixed
        grid = np.arange(0, 0.00301, 0.000025)
        cg = np.array([E.stats(restitch(pk, fl_base, tags_avail, tag, lambda c, f=f: f - LEVELS[tag])[m20])["cagr"] for f in grid])
        be = np.nan
        z = np.where((cg[:-1] > 0) & (cg[1:] <= 0))[0]
        if cg[0] <= 0: be = 0.0
        elif len(z): be = grid[z[0]] + (grid[1] - grid[0]) * cg[z[0]] / (cg[z[0]] - cg[z[0] + 1])
        chk = E.stats(restitch(pk, fl_base, tags_avail, tag, lambda c: 0.0)[m20])["cagr"]
        hs = E.stats(restitch(pk, fl_base, tags_avail, tag, lambda c: c.half_spread)[m20])
        hs22 = E.stats(restitch(pk, fl_base, tags_avail, tag, lambda c: c.half_spread)[m22])
        print(f" {su}{' (worst)' if su == worst else ''}: since 2022-01 CAGR {s22['cagr']:.3f} mdd {s22['mdd']:.3f} sharpe {s22['sharpe']:.2f} | entries/yr {avg('entries_per_yr'):.0f}"
              f" avg hold {avg('avg_hold_h'):.1f}h time-in-mkt {avg('time_in_mkt'):.2f} | traded notional/yr (x equity, 1-way, approx) {avg('turnover_1way_per_yr', 'avg_gross'):.0f}"
              f" avg gross {avg('avg_gross'):.2f} | restitch check {chk:.3f} | break-even fee (picks fixed) {be*1e4:.2f} bp"
              f" | + half-spread ({avg('half_spread')*1e4:.2f} bp avg): CAGR {hs['cagr']:.3f} mdd {hs['mdd']:.3f}; since 2022 {hs22['cagr']:.3f}")
        if su == worst:
            print("   CAGR vs fee, picks fixed:", {f"{f*1e4:.1f}bp": round(float(c), 3) for f, c in zip(grid[::4][:13], cg[::4][:13])})
            for p in pk[-2:]:
                print("   window", p["test_start"], "..", p["test_end"], "oos_ret", round(p["oos_ret"], 3), "is_cagr", round(p["is_cagr"], 3), "n picks", len(p["idx"]))
                for i in p["idx"][:6]:
                    print("      ", cfg.desc[i])
            print("   rule/univ/rebal mix of picks (all windows since 2020-09):")
            ii = [i for p in pks for i in p["idx"]]
            c = cfg.iloc[ii]
            print("    ", c.groupby(["family", "rule", "side", "rebal"]).size().to_dict()); print("    ", c.groupby(["univ"]).size().to_dict(), c.groupby("lev").size().to_dict())


for tag in LEVELS:
    g = G[tag]
    us = g[g.usable_all3]
    if len(us):
        detail(tag, us.iloc[0].space, us.iloc[0].selector)
        h1 = us[~us.space.str.endswith("M15")]
        if us.iloc[0].space.endswith("M15") and len(h1):
            detail(tag, h1.iloc[0].space, h1.iloc[0].selector)
        m = us[us.space.str.endswith("M15")]
        if not us.iloc[0].space.endswith("M15") and len(m):
            detail(tag, m.iloc[0].space, m.iloc[0].selector)
    else:
        print(f"\n=== fee {LEVELS[tag]:.2%}: NO usable rule; showing top non-usable")
        detail(tag, g.iloc[0].space, g.iloc[0].selector)
