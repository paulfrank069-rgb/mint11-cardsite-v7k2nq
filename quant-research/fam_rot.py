"""Family ROT: cross-asset momentum rotation. Fixed grid, 210 base signals x 147 engine variants.
All lookbacks are CALENDAR days on the forward-filled daily panel (SPY/GLD carry Friday's close over weekends)."""
import itertools
import numpy as np, pandas as pd
import engine

NAME = "ROT"
CRYPTO = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]
UNIVERSES = {"all": CRYPTO + ["SPY", "GLD"], "crypto": CRYPTO, "core4": ["BTC", "ETH", "SPY", "GLD"]}
LOOKBACKS = [5, 10, 20, 30, 60, 90, 120]
TOPK = [1, 2, 3]
VOL_WIN = 30


def build(P, L, K, absmom, weighting):
    """P: closes (T x N). Returns B (T x N); row t uses closes <= t only.
    Rank by L-calendar-day total return P[t]/P[t-L]-1 (needs both closes). Top K get a slot of 1/K each.
    absmom: a selected asset is dropped (slot -> cash) unless its own L-day return > 0.
    weighting 'iv': the held assets share (n_held/K) in proportion to 1/vol, vol = std of the last 30 daily
    returns (needs 30 returns; assets without it are not eligible in 'iv' mode)."""
    L, K, absmom = int(L), int(K), bool(absmom)
    ret = P / P.shift(L) - 1.0
    elig = ret.notna() & P.notna()
    vol = None
    if weighting == "iv":
        vol = P.pct_change(fill_method=None).rolling(VOL_WIN, min_periods=VOL_WIN).std()
        vol = vol.where(vol > 1e-12)
        elig &= vol.notna()
    r = ret.where(elig)
    rank = r.rank(axis=1, ascending=False, method="first")
    sel = (rank <= K) & elig
    if absmom:
        sel &= r > 0
    if weighting == "iv":
        iv = (1.0 / vol).where(sel, 0.0)
        s = iv.sum(axis=1)
        W = iv.div(s.where(s > 0), axis=0).mul(sel.sum(axis=1) / K, axis=0)
    else:
        W = sel.astype(float) / K
    return W.fillna(0.0).values


def base_signal(D, row):
    """Rebuild B (aligned to D['assets']) from one cfg row. D may be any engine.load(...) panel."""
    Dall = engine.load()
    cols = UNIVERSES[row["universe"]]
    b = build(Dall["P"][cols], row["lookback"], row["topk"], row["absmom"] in (True, 1, "True", "true", "1"), row["weighting"])
    B = pd.DataFrame(0.0, index=Dall["dates"], columns=D["assets"])
    B[cols] = b
    return B.values


def grid():
    for u, L, K, a in itertools.product(UNIVERSES, LOOKBACKS, TOPK, [True, False]):
        for w in (["ew"] if K == 1 else ["ew", "iv"]):
            yield u, L, K, a, w


def main():
    chunks, rows = [], []
    checked = set()
    for u, L, K, a, w in grid():
        D = engine.load(universe=UNIVERSES[u])
        key = (u, a, w)
        if key not in checked:  # look-ahead test for every rule type x universe
            engine.check_no_lookahead(lambda P: build(P, L, K, a, w), D)
            checked.add(key)
        B = build(D["P"], L, K, a, w)
        rets, meta = engine.run_grid(D, B)
        chunks.append(rets)
        base = (f"ROT top{K} of [{u}: {','.join(UNIVERSES[u])}] by {L}-calendar-day total return (ffilled daily panel), "
                f"abs-mom filter {'on (hold only if own return>0, else that slot in cash)' if a else 'off'}, "
                f"{'equal weight 1/K per slot' if w == 'ew' else 'inverse 30d daily-return vol weights scaled to n_held/K'}")
        for m in meta:
            rows.append(dict(family=NAME, universe=u, lookback=L, topk=K, absmom=a, weighting=w, **m,
                             desc=f"{base} | {m['lev']} | rebal {m['rebal']}"))
    print("look-ahead checks passed:", len(checked))
    engine.save_family(NAME, np.concatenate(chunks), pd.DataFrame(rows))


if __name__ == "__main__":
    main()
