import numpy as np, pandas as pd, engine as E, wf, x_carry as XC
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 200)
dates = E.load()["dates"]
X, CFG = wf.load_fams(["CARRY", "FUNDDIR"])
def sub(r, a, b=None):
    m = (dates >= a) & (dates <= (b or "2030"))
    s = E.stats(r[m]); return {k: round(float(s[k]), 3) for k in ("cagr", "mdd", "sharpe")}
for fam, se in [("FUNDDIR", "top10_dd20"), ("FUNDDIR", "cagr_dd20"), ("CARRY", "cagr_dd50"), ("CARRY", "sharpe"), ("CARRY", "top10_dd10")]:
    for su in ["R3", "R2", "EXP"]:
        r, pk = wf.walk(X, CFG, dates, [fam], su, {})[se]
        print(fam, se, su, "| 2020-09..:", sub(r, "2020-09-01"), "| 2021-09..:", sub(r, "2021-09-01"), "| 2022-01..:", sub(r, "2022-01-01"))
        if fam == "FUNDDIR" and su == "R3":
            p = [q for q in pk if q["test_start"] == "2020-09-01"][0]
            print("   first-window pick (train", p["train_start"], "; is_cagr", round(p["is_cagr"], 2), "is_mdd", round(p["is_mdd"], 2), "):", [CFG[fam].desc[i] for i in p["idx"]][:4])
XP, Dc, D0 = XC.panels(); P = D0["P"]
print("first nonzero return date CARRY:", dates[np.argmax(np.abs(X["CARRY"]).sum(0) > 0)], " FUNDDIR:", dates[np.argmax(np.abs(X["FUNDDIR"]).sum(0) > 0)])
for name, Bc in [("ALL10 > SMA100", (P > P.rolling(100).mean()).values / 10.0), ("ALL10 hold", np.isfinite(P.values) / 10.0),
                 ("FUNDDIR ALL10 above F14 sma100", XC.build_funddir(XP, 14, "above", "sma100", "ALL10")), ("FUNDDIR ALL10 above F14 none", XC.build_funddir(XP, 14, "above", "none", "ALL10"))]:
    r, m = E.run_grid(D0, Bc, levs=[("fix", 1, 1)], rebals=["D"])
    print("1x daily", name, "| 2020-09..:", sub(r[0], "2020-09-01"), "| 2022-01..:", sub(r[0], "2022-01-01"))
