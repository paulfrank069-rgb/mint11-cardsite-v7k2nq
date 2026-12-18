"""Family RP: risk parity / inverse volatility, always invested. 28 base signals x 147 engine variants.
Vol lookbacks are CALENDAR days of daily returns on the forward-filled panel (SPY/GLD have zero weekend returns,
so their daily vol is understated by ~sqrt(5/7) versus a trading-day estimate; stated, not corrected)."""
import numpy as np, pandas as pd
import engine

NAME = "RP"
CRYPTO = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]
UNIVERSES = {"all": CRYPTO + ["SPY", "GLD"], "crypto": CRYPTO,
             "core4": ["BTC", "ETH", "SPY", "GLD"], "core3": ["BTC", "SPY", "GLD"]}
VOLWINS = [20, 60, 120]
METHOD_TXT = {"iv": "inverse-vol weights (1/sigma, normalised to sum 1)",
              "erc": "naive risk parity, inverse-variance weights (1/sigma^2, normalised to sum 1)",
              "ew": "equal weight"}


def build(P, method, volwin=0):
    """P: closes (T x N). Row t uses closes <= t only. Weights sum to 1 over eligible assets (0 if none).
    ew: eligible = price exists. iv/erc: eligible = `volwin` daily returns available (sigma = their std)."""
    if method == "ew":
        raw = P.notna().astype(float)
    else:
        volwin = int(volwin)
        vol = P.pct_change(fill_method=None).rolling(volwin, min_periods=volwin).std()
        vol = vol.where((vol > 1e-12) & P.notna())
        raw = (1.0 / vol if method == "iv" else 1.0 / vol ** 2).fillna(0.0)
    s = raw.sum(axis=1)
    return raw.div(s.where(s > 0), axis=0).fillna(0.0).values


def base_signal(D, row):
    Dall = engine.load()
    cols = UNIVERSES[row["universe"]]
    b = build(Dall["P"][cols], row["method"], row["volwin"])
    B = pd.DataFrame(0.0, index=Dall["dates"], columns=D["assets"])
    B[cols] = b
    return B.values


def grid():
    for u in UNIVERSES:
        for m in ("iv", "erc"):
            for w in VOLWINS:
                yield u, m, w
        yield u, "ew", 0


def main():
    chunks, rows, checked = [], [], set()
    for u, m, w in grid():
        D = engine.load(universe=UNIVERSES[u])
        if (u, m) not in checked:
            engine.check_no_lookahead(lambda P: build(P, m, w), D)
            checked.add((u, m))
        rets, meta = engine.run_grid(D, build(D["P"], m, w))
        chunks.append(rets)
        base = (f"RP {METHOD_TXT[m]} over [{u}: {','.join(UNIVERSES[u])}], always invested in every asset "
                + ("with a price" if m == "ew" else f"with {w} calendar days of daily returns (sigma = {w}d std, ffilled daily panel)"))
        for mm in meta:
            rows.append(dict(family=NAME, universe=u, method=m, volwin=w, **mm,
                             desc=f"{base} | {mm['lev']} | rebal {mm['rebal']}"))
    print("look-ahead checks passed:", len(checked))
    engine.save_family(NAME, np.concatenate(chunks), pd.DataFrame(rows))


if __name__ == "__main__":
    main()
