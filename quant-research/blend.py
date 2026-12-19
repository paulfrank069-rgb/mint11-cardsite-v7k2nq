"""Strategy-of-strategies: equal-weight blend of walk-forward sleeves, then lever the blend.
Rule-compliant by construction: every sleeve is restricted to configs with leverage cap 1x (gross <= 1), so the blend has gross <= 1
and a blend multiplier k <= 3 keeps total gross <= 3x. Borrow 6%/yr is charged on (k-1) as if gross were always 1 (conservative).
One selector for every sleeve, fixed in advance: top50_dd25. Sleeve list was chosen AFTER seeing which families were usable (hindsight flag)."""
import numpy as np, pandas as pd, engine as E, wf
SEL = "top50_dd25"
SLEEVES = ["H4TREND", "H4LS", "TRENDPF", "ROT", "RP", "SWITCHA", "H1MOM", "CARRY", "STKROT"]
dates = E.load()["dates"]
X, CFG = wf.load_fams(SLEEVES)
for f in SLEEVES:
    keep = (CFG[f]["lev_cap"] <= 1.0).values.copy()
    if f == "STKROT":
        ucol = [c for c in CFG[f].columns if c.lower().startswith("univ")][0]
        keep &= (CFG[f][ucol].astype(str) != "all_lev").values
    X[f] = np.ascontiguousarray(X[f][keep]); CFG[f] = CFG[f][keep].reset_index(drop=True)
    print(f, "configs with cap 1x:", keep.sum())
ser = {}
for su in wf.SETUPS:
    for f in SLEEVES:
        ser[(f, su)] = wf.walk(X, CFG, dates, [f], su, {})[SEL][0]
m0 = dates >= wf.COMMON_START; m1 = dates >= pd.Timestamp("2022-01-01")
def st(r, m):
    s = E.stats(r[m], dates[m]); return s["cagr"], s["mdd"], s["sharpe"]
print("\nsleeves alone (worst setup by CAGR): cagr / mdd / sharpe 2020-09.. | cagr 2022..")
for f in SLEEVES:
    w = min(wf.SETUPS, key=lambda su: st(ser[(f, su)], m0)[0]); a = st(ser[(f, w)], m0); b = st(ser[(f, w)], m1)
    print(f"  {f:8s} {a[0]:6.1%} {a[1]:5.0%} {a[2]:5.2f} | {b[0]:6.1%}")
c = pd.DataFrame({f: ser[(f, 'R3')][m0] for f in SLEEVES}).corr()
print("\nmean pairwise correlation of sleeve daily returns:", round((c.values.sum() - len(c)) / (len(c) ** 2 - len(c)), 2))
def lever(r, k=None, vt=None):
    if vt is not None:
        vol = pd.Series(r).rolling(60).std().shift(1) * np.sqrt(365)   # trailing, known before the day
        k = (vt / vol).clip(upper=3.0).fillna(1.0).values
    k = np.broadcast_to(k, r.shape)
    return k * r - np.maximum(k - 1, 0) * E.BORROW / 365
rows = []
for name, fl in {"all 9 sleeves": SLEEVES, "8 sleeves, no stocks (hindsight stock list removed)": SLEEVES[:-1],
                 "crypto trend + stocks + carry (3)": ["H4TREND", "STKROT", "CARRY"]}.items():
    for lab, kw in [("1x", dict(k=1.0)), ("2x", dict(k=2.0)), ("3x", dict(k=3.0)), ("voltarget 20% cap 3x", dict(vt=.2)),
                    ("voltarget 30% cap 3x", dict(vt=.3)), ("voltarget 40% cap 3x", dict(vt=.4))]:
        res = []
        for su in wf.SETUPS:
            r = lever(np.mean([ser[(f, su)] for f in fl], axis=0), **kw); res.append(st(r, m0) + (st(r, m1)[0], st(r, m1)[1]))
        res = np.array(res); i = res[:, 0].argmin()
        rows.append(dict(blend=name, leverage=lab, cagr_worst_setup=res[i, 0], geo_month=(1 + res[i, 0]) ** (1 / 12) - 1, max_dd_any_setup=res[:, 1].max(),
                         sharpe=res[i, 2], cagr_2022on=res[:, 3].min(), dd_2022on=res[:, 4].max()))
out = pd.DataFrame(rows); out.to_csv("results_blend.csv", index=False)
pd.set_option("display.width", 220); print(); print(out.round(3).to_string(index=False))
