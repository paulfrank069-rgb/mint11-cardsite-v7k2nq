"""Family TREND: per-asset trend following, single asset.
12 assets x 13 fixed rules = 156 base signals x 147 engine variants = 22,932 configs.
All indicators use daily closes with CALENDAR-DAY lookbacks on the forward-filled panel
(SPY/GLD carry Friday's close over weekends/holidays). A rule is ON only once the asset has
the full lookback of history. Signals at row t use closes <= t only; the engine does the lag.
"""
import numpy as np, pandas as pd
import engine

MA_PAIRS = [(1, 20), (1, 50), (1, 100), (1, 200), (5, 20), (10, 50), (20, 100), (50, 200)]
DON_N = [10, 20, 55, 100]
TSMOM_N = [90]
# (rule_type, p1, p2): ma -> (fast, slow); don -> (N entry, N//2 exit); tsmom -> (lookback, 0)
RULES = [("ma", f, s) for f, s in MA_PAIRS] + [("don", n, n // 2) for n in DON_N] + [("tsmom", n, 0) for n in TSMOM_N]


def rule_name(rt, p1, p2):
    return {"ma": f"ma_{p1}_{p2}", "don": f"don_{p1}_{p2}", "tsmom": f"tsmom_{p1}"}[rt]


def rule_desc(rt, p1, p2):
    if rt == "ma":
        f = "close" if p1 == 1 else f"SMA({p1}d)"
        return f"long when {f} > SMA({p2}d)"
    if rt == "don":
        return (f"Donchian: enter long when close >= highest close of last {p1}d (incl. today), "
                f"exit when close <= lowest close of last {p2}d")
    return f"TSMOM: long when close[t]/close[t-{p1}d]-1 > 0"


def trend_on(P, rt, p1, p2):
    """P: DataFrame of closes (NaN before listing). Returns float DataFrame of 0/1, causal."""
    p1, p2 = int(p1), int(p2)
    if rt == "ma":
        fast = P if p1 == 1 else P.rolling(p1, min_periods=p1).mean()
        slow = P.rolling(p2, min_periods=p2).mean()
        on = (fast > slow) & slow.notna() & P.notna()
        return on.astype(float)
    if rt == "don":
        hi = P.rolling(p1, min_periods=p1).max()
        lo = P.rolling(p2, min_periods=p2).min()
        ent = (P >= hi) & hi.notna()          # needs the full N days of history
        ext = (P <= lo) & lo.notna() & ~ent    # entry wins a tie (only possible on a flat window)
        st = pd.DataFrame(np.where(ent, 1.0, np.where(ext, 0.0, np.nan)), index=P.index, columns=P.columns)
        return st.ffill().fillna(0.0) * P.notna()
    if rt == "tsmom":
        past = P.shift(p1)
        on = (P / past - 1 > 0) & past.notna() & P.notna()
        return on.astype(float)
    raise ValueError(rt)


def build(P, asset, rt, p1, p2):
    B = pd.DataFrame(0.0, index=P.index, columns=P.columns)
    B[asset] = trend_on(P[[asset]], rt, p1, p2)[asset]
    return B.values


def base_signal(D, row):
    """Rebuild B (T x len(D['assets'])) from one cfg row. D = engine.load() (full 12-asset panel)."""
    return build(D["P"], row["asset"], row["rule_type"], int(row["p1"]), int(row["p2"]))


def main():
    D = engine.load()
    for rt, p1, p2 in RULES:  # every rule (hence every rule type), on a crypto and a traditional asset
        for a in ("BTC", "SOL", "SPY"):
            engine.check_no_lookahead(lambda P: build(P, a, rt, p1, p2), D)
            engine.check_no_lookahead(lambda P: build(P, a, rt, p1, p2), D, cut=4000)
    print("look-ahead test passed: all 13 rules x (BTC, SOL, SPY) x 2 cuts")
    chunks, rows = [], []
    for a in D["assets"]:
        for rt, p1, p2 in RULES:
            B = build(D["P"], a, rt, p1, p2)
            assert not (np.isnan(D["P"].values) & (B > 0)).any()
            rets, meta = engine.run_grid(D, B)
            chunks.append(rets)
            for m in meta:
                rows.append(dict(family="TREND", asset=a, rule=rule_name(rt, p1, p2), rule_type=rt, p1=p1, p2=p2,
                                 frac_on=float(B.sum(1).mean()), **m,
                                 desc=f"TREND {a}: {rule_desc(rt, p1, p2)}, else cash (calendar-day lookbacks on ffilled daily closes)"
                                      f" | {m['lev']} | rebal {m['rebal']}"))
    engine.save_family("TREND", np.concatenate(chunks), pd.DataFrame(rows))


if __name__ == "__main__":
    main()
