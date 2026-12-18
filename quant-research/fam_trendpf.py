"""Family TRENDPF: trend-filtered portfolios (trend filter x equal-weight / inverse-vol allocation).
3 universes x 13 rules x 4 weightings = 156 base signals x 147 engine variants = 22,932 configs.
Calendar-day lookbacks on the forward-filled daily panel. Inverse vol = 1 / std of the last 30
daily (calendar-day) simple returns; an asset without 30 returns of history (or zero vol) gets no
inverse-vol weight. Signals at row t use closes <= t only; the engine does lag/costs/leverage.
"""
import numpy as np, pandas as pd
import engine
from fam_trend import RULES, rule_name, rule_desc, trend_on

CRYPTO = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]
UNIV = {"all": CRYPTO + ["SPY", "GLD"], "crypto": CRYPTO, "core4": ["BTC", "ETH", "SPY", "GLD"]}
WEIGHTS = ["slots", "active_ew", "active_iv", "slots_iv"]
VOL_WIN = 30
WDESC = {
    "slots": "each ON asset gets 1/N_alive (N_alive = universe assets with a price), OFF share in cash",
    "active_ew": "equal weight among ON assets, fully invested if any ON",
    "active_iv": "inverse 30d-vol weights among ON assets, fully invested if any ON",
    "slots_iv": "inverse 30d-vol weights over all alive assets (sum 1), OFF assets' share in cash",
}


def _norm(W):
    s = W.sum(axis=1)
    return W.div(s.where(s > 0), axis=0).fillna(0.0)


def build(P, universe, rt, p1, p2, weighting):
    """P: full price DataFrame. Returns B (T x P.shape[1]); zero outside the universe."""
    cols = UNIV[universe]
    Q = P[cols]
    on = trend_on(Q, rt, p1, p2)
    alive = Q.notna().astype(float)
    if weighting == "slots":
        n = alive.sum(axis=1)
        W = on.div(n.where(n > 0), axis=0).fillna(0.0)
    elif weighting == "active_ew":
        W = _norm(on)
    else:
        vol = Q.pct_change(fill_method=None).rolling(VOL_WIN, min_periods=VOL_WIN).std()
        iv = (1.0 / vol.where(vol > 0)).fillna(0.0) * alive
        W = _norm(iv * on) if weighting == "active_iv" else _norm(iv) * on
    B = pd.DataFrame(0.0, index=P.index, columns=P.columns)
    B[cols] = W
    return B.values


def base_signal(D, row):
    """Rebuild B (T x len(D['assets'])) from one cfg row. D = engine.load() (full 12-asset panel)."""
    return build(D["P"], row["universe"], row["rule_type"], int(row["p1"]), int(row["p2"]), row["weighting"])


def main():
    D = engine.load()
    for u in UNIV:  # every rule x every weighting x every universe
        for rt, p1, p2 in RULES:
            for w in WEIGHTS:
                engine.check_no_lookahead(lambda P: build(P, u, rt, p1, p2, w), D)
                engine.check_no_lookahead(lambda P: build(P, u, rt, p1, p2, w), D, cut=4000)
    print("look-ahead test passed: all 156 base signals x 2 cuts")
    chunks, rows = [], []
    for u, cols in UNIV.items():
        for rt, p1, p2 in RULES:
            for w in WEIGHTS:
                B = build(D["P"], u, rt, p1, p2, w)
                assert not (np.isnan(D["P"].values) & (B > 0)).any() and B.sum(1).max() <= 1 + 1e-9
                rets, meta = engine.run_grid(D, B)
                chunks.append(rets)
                for m in meta:
                    rows.append(dict(family="TRENDPF", universe=u, rule=rule_name(rt, p1, p2), rule_type=rt, p1=p1, p2=p2,
                                     weighting=w, avg_invested=float(B.sum(1).mean()), **m,
                                     desc=f"TRENDPF [{u}: {' '.join(cols)}] trend filter per asset: {rule_desc(rt, p1, p2)}; "
                                          f"weights: {WDESC[w]} (calendar-day lookbacks on ffilled daily closes)"
                                          f" | {m['lev']} | rebal {m['rebal']}"))
    engine.save_family("TRENDPF", np.concatenate(chunks), pd.DataFrame(rows))


if __name__ == "__main__":
    main()
