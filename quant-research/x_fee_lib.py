"""Extension `fee` (LOW-FEE INTRADAY): shared helpers. Relaxes the study's 0.1% fee to maker-level fees on purpose.
Families are saved as F<bp>_<FAM>, e.g. F00_H1MOM (0.00%), F01_ (0.01%), F02_ (0.02%), F05_ (0.05%)."""
import time
import numpy as np, pandas as pd
import engine

FEES = {"F00": 0.0, "F01": 0.0001, "F02": 0.0002, "F05": 0.0005}
HALF_SPREAD = {"BTC": 0.00005, "ETH": 0.00005}      # 0.5 bp; every other coin 2 bp
HS_OTHER = 0.0002


def half_spread(univ, cols):
    cs = list(cols) if univ.startswith("slots") else [univ]
    return float(np.mean([HALF_SPREAD.get(c, HS_OTHER) for c in cs]))


def hold_stats(B, P, mask, univ, bar_hours):
    """Per-coin position episodes on the SAMPLED signal (held between samples).
    entries/yr = openings or sign flips per year summed over coins; avg_hold_h = bars in position / entries * bar length;
    turnover = one-way traded notional per year at 1x base weights (ignores drift and the leverage layer); time_in_mkt."""
    cols = list(P.columns) if univ.startswith("slots") else [univ]
    first = min(P[c].first_valid_index() for c in cols)
    yrs = (P.index[-1] - first).days / 365.0
    idx = np.maximum.accumulate(np.where(mask, np.arange(len(B)), 0))
    Bh = B[idx]
    Bh[: int(np.argmax(mask))] = 0.0
    sg = np.sign(Bh)
    ent = ((sg[1:] != 0) & (sg[1:] != sg[:-1])).sum()
    inpos = (sg != 0).sum()
    return dict(entries_per_yr=ent / yrs, avg_hold_h=(inpos / max(ent, 1)) * bar_hours,
                turnover_1way_per_yr=np.abs(np.diff(Bh, axis=0)).sum() / yrs,
                time_in_mkt=inpos / max(1, (P[cols].notna().values.sum())))


def run_family_set(D, specs, build, fee_tags, levs, rebals, bars_per_day, vol_win, bar_hours, masks, sched_txt, check=True):
    """Build each base signal once, simulate it at every fee level, save one family per (fee, spec['family'])."""
    daily = engine.load()["dates"]
    fams = sorted(set(s["family"] for s in specs))
    out = {(ft, f): ([], []) for ft in fee_tags for f in fams}
    t0 = time.time()
    for i, s in enumerate(specs):
        B = build(D["P"], s)
        if check:
            engine.check_no_lookahead(lambda P: build(P, s), D)
            engine.check_no_lookahead(lambda P: build(P, s), D, cut=int(len(D["P"]) * 0.5) + 7)
        hs = half_spread(s["univ"], D["P"].columns)
        st = {r: hold_stats(B, D["P"], masks[r], s["univ"], bar_hours) for r in rebals}
        for ft in fee_tags:
            engine.FEE = FEES[ft]
            rets, meta = engine.run_grid(D, B, levs=levs, rebals=rebals, vol_win=vol_win, bars_per_day=bars_per_day)
            out[(ft, s["family"])][0].append(engine.to_daily(rets, D["dates"], daily))
            for m in meta:
                out[(ft, s["family"])][1].append(dict(s, **m, **st[m["rebal"]], fee=FEES[ft], half_spread=hs, base_id=i,
                                                     desc=f"{s['base']} | {sched_txt[m['rebal']]} | {m['lev']} | fee {FEES[ft]:.2%}"))
            del rets
        if i % 10 == 0:
            print(i, len(specs), round(time.time() - t0), "s", flush=True)
    if check:
        print("look-ahead check passed for all", len(specs), "base signals (2 cut points each)")
    for (ft, f), (r, c) in out.items():
        engine.save_family(f"{ft}_{f}", np.concatenate(r), pd.DataFrame(c).drop(columns=["base"]))
