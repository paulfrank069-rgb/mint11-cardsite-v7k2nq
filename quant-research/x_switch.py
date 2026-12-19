"""Extension `switch`: DIRECTIONAL SWITCHING. At each rebalance hold only the K most attractive instruments,
each LONG or SHORT, switching freely between coins, SPY and GLD.  Grid fixed before looking at results.

Daily (families SWITCHA = modes abs + best_and_worst, SWITCHB = long_only_best + short_only_worst):
  19 scores x 4 modes x K{1,2,3} x 3 universes = 684 base signals x 4 rebalance schedules x 6 leverage variants = 16,416.
4h   (family SWITCH4H, crypto only): 12 scores x 3 modes x K{1,2,3} = 108 base x 2 schedules x 6 lev = 1,296.

Scores (row t uses closes <= t only; calendar-day lookbacks on the forward-filled daily panel, like fam_rot):
  ret:L     P[t]/P[t-L]-1
  radj:L    ret:L / (vol * sqrt(L)),  vol = std of the last VOLW bar returns (30 daily / 180 4h bars; full window needed)
  blend     mean of radj:10, radj:30, radj:90 (all three needed)
  sma:n     (P[t]/SMA_n[t]-1) / vol   (n closes needed)
Modes (slot = 1/K, or 0.5/K per side for best_and_worst; unfilled slots stay in cash):
  abs               top K by |score|; long if score>0, short if score<0
  long_only_best    top K by score, held long only if score>0          (control; ~ fam_rot with abs-mom filter)
  short_only_worst  bottom K by score, held short only if score<0
  best_and_worst    top K by score long (only if score>0) at 0.5/K each AND bottom K short (only if score<0) at 0.5/K each
"""
import itertools, sys
import numpy as np, pandas as pd
import engine as E

CRYPTO = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]
UNIVERSES = {"all": CRYPTO + ["SPY", "GLD"], "crypto": CRYPTO, "core4": ["BTC", "ETH", "SPY", "GLD"]}
LB = [5, 10, 20, 30, 60, 90, 120]
SCORES = [f"ret:{L}" for L in LB] + [f"radj:{L}" for L in LB] + ["blend"] + [f"sma:{n}" for n in (20, 50, 100, 200)]
LB4 = [6, 18, 42, 84, 180, 360]
SCORES4 = [f"ret:{L}" for L in LB4] + [f"radj:{L}" for L in LB4]
MODES_A = ["abs", "best_and_worst"]
MODES_B = ["long_only_best", "short_only_worst"]
MODES4 = ["abs", "best_and_worst", "long_only_best"]
KS = [1, 2, 3]
REBALS_D = ["D", "W0", "W3", "ME"]
LEVS = [("fix", 1, 1), ("fix", 2, 2), ("fix", 3, 3), ("vt", 0.4, 3), ("vt", 0.8, 3), ("vt", 1.2, 3)]


def score(P, kind, volw=30):
    name, _, arg = kind.partition(":")
    vol = P.pct_change(fill_method=None).rolling(volw, min_periods=volw).std()
    vol = vol.where(vol > 1e-12)
    if name == "ret":
        s = P / P.shift(int(arg)) - 1.0
    elif name == "radj":
        L = int(arg)
        s = (P / P.shift(L) - 1.0) / (vol * np.sqrt(L))
    elif name == "blend":
        s = sum((P / P.shift(L) - 1.0) / (vol * np.sqrt(L)) for L in (10, 30, 90)) / 3.0
    elif name == "sma":
        n = int(arg)
        s = (P / P.rolling(n, min_periods=n).mean() - 1.0) / vol
    else:
        raise ValueError(kind)
    return s.where(P.notna())


def build(P, kind, mode, K, volw=30):
    """P: closes (T x N). Returns signed B (T x N), sum |w| <= 1; row t uses closes <= t only."""
    K = int(K)
    s = score(P, kind, volw)
    hi = s.rank(axis=1, ascending=False, method="first")
    lo = s.rank(axis=1, ascending=True, method="first")
    if mode == "abs":
        ra = s.abs().rank(axis=1, ascending=False, method="first")
        W = np.sign(s).where(ra <= K, 0.0) / K
    elif mode == "long_only_best":
        W = ((hi <= K) & (s > 0)).astype(float) / K
    elif mode == "short_only_worst":
        W = -((lo <= K) & (s < 0)).astype(float) / K
    elif mode == "best_and_worst":
        W = ((hi <= K) & (s > 0)).astype(float) * (0.5 / K) - ((lo <= K) & (s < 0)).astype(float) * (0.5 / K)
    else:
        raise ValueError(mode)
    return W.fillna(0.0).values


def base_signal(row, D=None, D4=None):
    """Rebuild (D_used, B) from a cfg row."""
    if row["family"] == "SWITCH4H":
        D4 = D4 or E.load_4h()
        return D4, build(D4["P"], row["score"], row["mode"], row["topk"], 180)
    Du = E.load(universe=UNIVERSES[row["universe"]])
    return Du, build(Du["P"], row["score"], row["mode"], row["topk"], 30)


def describe(fam, u, cols, kind, mode, K, bar):
    name, _, arg = kind.partition(":")
    vw = "30 daily" if bar == "day" else "180 4h-bar"
    sd = {"ret": f"{arg}-{bar} return P[t]/P[t-{arg}]-1",
          "radj": f"{arg}-{bar} return / (std of last {vw} returns * sqrt({arg}))",
          "blend": f"mean of the 10/30/90-{bar} returns each divided by (std of last {vw} returns * sqrt(L))",
          "sma": f"(close/SMA({arg})-1) / std of last {vw} returns"}[name]
    md = {"abs": f"hold the {K} assets with the largest |score|, LONG if score>0 / SHORT if score<0, 1/{K} of equity each",
          "long_only_best": f"hold the top {K} by score LONG, each only if its score>0, 1/{K} each (else that slot in cash)",
          "short_only_worst": f"hold the bottom {K} by score SHORT, each only if its score<0, 1/{K} each (else that slot in cash)",
          "best_and_worst": f"LONG the top {K} by score (only if score>0) and SHORT the bottom {K} (only if score<0), {0.5 / K:.4g} of equity each"}[mode]
    return f"{fam} universe [{u}: {','.join(cols)}], score = {sd}; {md}"


def run_daily(name, modes):
    chunks, rows, checked = [], [], set()
    for u, kind, mode, K in itertools.product(UNIVERSES, SCORES, modes, KS):
        D = E.load(universe=UNIVERSES[u])
        key = (u, kind.partition(":")[0], mode)
        if key not in checked:
            E.check_no_lookahead(lambda P: build(P, kind, mode, K), D)
            checked.add(key)
        B = build(D["P"], kind, mode, K)
        rets, meta = E.run_grid(D, B, levs=LEVS, rebals=REBALS_D)
        chunks.append(rets)
        base = describe(name, u, UNIVERSES[u], kind, mode, K, "day")
        for m in meta:
            rows.append(dict(family=name, universe=u, score=kind, mode=mode, topk=K, **m, desc=f"{base} | {m['lev']} | rebal {m['rebal']}"))
    print(name, "look-ahead checks passed:", len(checked), flush=True)
    E.save_family(name, np.concatenate(chunks), pd.DataFrame(rows))


def run_4h():
    name = "SWITCH4H"
    D = E.load_4h(); dd = E.load()["dates"]
    chunks, rows, checked = [], [], set()
    for kind, mode, K in itertools.product(SCORES4, MODES4, KS):
        key = (kind.partition(":")[0], mode)
        if key not in checked:
            E.check_no_lookahead(lambda P: build(P, kind, mode, K, 180), D)
            checked.add(key)
        B = build(D["P"], kind, mode, K, 180)
        rets, meta = E.run_grid(D, B, levs=LEVS, rebals=E.REBALS_4H, bars_per_day=6)
        chunks.append(E.to_daily(rets, D["dates"], dd))
        base = describe(name, "crypto", D["assets"], kind, mode, K, "4h-bar")
        for m in meta:
            rows.append(dict(family=name, universe="crypto", score=kind, mode=mode, topk=K, **m, desc=f"{base} | {m['lev']} | rebal {m['rebal']}"))
    print(name, "look-ahead checks passed:", len(checked), flush=True)
    E.save_family(name, np.concatenate(chunks), pd.DataFrame(rows))


if __name__ == "__main__":
    what = sys.argv[1:] or ["A", "B", "4H"]
    if "A" in what:
        run_daily("SWITCHA", MODES_A)
    if "B" in what:
        run_daily("SWITCHB", MODES_B)
    if "4H" in what:
        run_4h()
