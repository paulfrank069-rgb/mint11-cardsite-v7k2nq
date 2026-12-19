"""Extension `stocks`: momentum rotation (STKROT) and long/short switching (STKLS) over
60 US large caps + ETFs (+ leveraged ETFs) + the 10 coins. Grid fixed before any result was seen."""
import itertools, sys
import numpy as np, pandas as pd
import engine as E

REBALS = ["W0", "W3", "ME"]
LEVS = [("fix", 1, 1), ("fix", 2, 2), ("fix", 3, 3), ("vt", 0.4, 3), ("vt", 0.8, 3), ("vt", 1.2, 3)]
UNIS = ["stk", "stk_etf", "all_nolev", "all_lev"]


def load():
    d = pd.read_pickle(f"{E.DATA}/stocks/panel_stocks.pkl")
    P = d["P"]
    R = P.pct_change(fill_method=None).fillna(0.0)
    tr = np.ones(P.shape, dtype=np.bool_)
    for j, c in enumerate(P.columns):
        if c not in d["crypto"]:
            tr[:, j] = d["tday"].values
    D = dict(dates=P.index, assets=list(P.columns), P=P, R=R, tday=d["tday"], tradable=tr)
    U = {"stk": d["stocks"], "stk_etf": d["stocks"] + d["etfs"], "all_nolev": d["stocks"] + d["etfs"] + d["crypto"],
         "all_lev": d["stocks"] + d["etfs"] + d["crypto"] + d["lev"]}
    return D, U, d


def rot(P, cols, L, skip, K, absf):
    """Long-only: top K by L-day return (optionally skipping the last 5 days), equal weight 1/K.
    absf: only assets whose own score > 0; empty slots stay in cash."""
    X = P[cols]
    s = (X.shift(5) / X.shift(L) - 1) if skip else (X / X.shift(L) - 1)
    if absf:
        s = s.where(s > 0)
    rk = s.rank(axis=1, ascending=False, method="first")
    W = ((rk <= K) & s.notna()).astype(float) / K
    return W.reindex(columns=P.columns).fillna(0.0).values


def ls(P, cols, L, mode, K):
    """score = L-day return / 60d daily vol. abs: K largest |score|, sign of score, 1/K each.
    ls: long top K, short bottom K, 0.5/K each (needs >= 2K scored assets)."""
    X = P[cols]
    vol = X.pct_change(fill_method=None).rolling(60, min_periods=60).std()
    s = (X / X.shift(L) - 1) / vol.where(vol > 0)
    if mode == "abs":
        rk = s.abs().rank(axis=1, ascending=False, method="first")
        W = np.sign(s).where(rk <= K, 0.0).fillna(0.0) / K
    else:
        hi = s.rank(axis=1, ascending=False, method="first")
        lo = s.rank(axis=1, ascending=True, method="first")
        n = s.notna().sum(axis=1)
        W = ((hi <= K).astype(float) - (lo <= K).astype(float)) * 0.5 / K
        W = W.where(s.notna(), 0.0).mul((n >= 2 * K).astype(float), axis=0)
    return W.reindex(columns=P.columns).fillna(0.0).values


def grids():
    g1 = list(itertools.product(UNIS, [20, 60, 120, 250], [True, False], [1, 3, 5, 10], [False, True]))
    g2 = list(itertools.product(UNIS, [20, 60, 120], ["abs", "ls"], [1, 3, 5]))
    assert len(g1) == 256 and len(g2) == 72
    return g1, g2


def main():
    D, U, d = load()
    g1, g2 = grids()
    # look-ahead tests: every rule type x every option, on the widest universe
    for (L, skip, K, absf) in itertools.product([20, 250], [True, False], [1, 10], [False, True]):
        E.check_no_lookahead(lambda P: rot(P, U["all_lev"], L, skip, K, absf), D)
    for (L, mode, K) in itertools.product([20, 120], ["abs", "ls"], [1, 5]):
        E.check_no_lookahead(lambda P: ls(P, U["all_lev"], L, mode, K), D)
    print("look-ahead checks passed")
    common = E.load()["dates"]
    assert D["dates"].equals(common)
    for name, grid in (("STKROT", g1), ("STKLS", g2)):
        rets, cfg = [], []
        for p in grid:
            if name == "STKROT":
                u, L, skip, K, absf = p
                B = rot(D["P"], U[u], L, skip, K, absf)
                par = dict(universe=u, L=L, skip5=skip, K=K, absf=absf)
                rule = (f"long top {K} of [{u}] by {L}d return{' skipping last 5d' if skip else ''}, equal weight 1/{K}"
                        f"{', only if own return > 0 (else cash)' if absf else ''}")
            else:
                u, L, mode, K = p
                B = ls(D["P"], U[u], L, mode, K)
                par = dict(universe=u, L=L, mode=mode, K=K)
                rule = (f"[{u}] score={L}d return/60d vol; " + (f"hold {K} largest |score| long or short by sign, 1/{K} each" if mode == "abs"
                        else f"long top {K} / short bottom {K}, half gross each"))
            r, meta = E.run_grid(D, B, levs=LEVS, rebals=REBALS)
            rets.append(r)
            for m in meta:
                cfg.append(dict(par, **m, desc=f"{rule}; rebalance {m['rebal']}; leverage {m['lev']}"))
        rets = np.concatenate(rets)
        print(name, rets.shape, "nan:", int(np.isnan(rets).sum()))
        E.save_family(name, rets, cfg)
        del rets


if __name__ == "__main__":
    main()
