"""How accurate must an asset+direction selector be to make 20%/month with max DD < 50%?
Monte Carlo on REAL weekly returns (2020-09..2026-12) of the 12 instruments. Each week the selector holds ONE random instrument,
long or short, and gets the direction right with probability p (otherwise wrong). Costs: 0.1% per side on the full notional each
week (worst case: always switching), 6%/yr borrow above 1x, account wiped if a week loses 100%."""
import numpy as np, pandas as pd, engine as E
D = E.load(); P = D["P"][D["P"].index >= "2020-08-25"]
W = P.resample("W-MON").last().pct_change(fill_method=None).iloc[1:]
W = W[W.index >= "2020-09-01"]
R = W.values; T, N = R.shape; ok = ~np.isnan(R)
rng = np.random.default_rng(7)
rows = []
for lev in (1, 2, 3):
    for p in (0.50, 0.52, 0.55, 0.58, 0.60, 0.65, 0.70, 0.75, 0.80):
        gm, dd, ruin = [], [], 0
        for _ in range(400):
            eq = 1.0; peak = 1.0; mdd = 0.0; dead = False
            for t in range(T):
                j = rng.choice(np.flatnonzero(ok[t])); r = R[t, j]
                sgn = np.sign(r) if rng.random() < p else -np.sign(r)
                x = lev * sgn * r - 2 * 0.001 * lev - max(lev - 1, 0) * 0.06 / 52
                eq *= max(1 + x, 0.0)
                if eq <= 0: dead = True; break
                peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak)
            if dead: ruin += 1; gm.append(-1.0); dd.append(1.0)
            else: gm.append(eq ** (1 / (T / 52 * 12)) - 1); dd.append(mdd)
        rows.append(dict(leverage=lev, hit_rate=p, median_geo_month=np.median(gm), median_maxDD=np.median(dd),
                         share_paths_20pct_and_dd50=np.mean((np.array(gm) >= 0.2) & (np.array(dd) <= 0.5)), ruined=ruin / 400))
out = pd.DataFrame(rows); out.to_csv("skill_needed.csv", index=False)
print("weeks", T, "| mean |weekly move| per asset-week:", round(np.nanmean(np.abs(R)), 4))
print(out.round(3).to_string(index=False))
