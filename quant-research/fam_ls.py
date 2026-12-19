"""Round 3: long/short families (added after the long-only search fell short of the target).
LS     - daily: per-asset and portfolio long/short trend, and market-neutral cross-sectional crypto momentum.
H4LS   - 4h bars: long/short trend on crypto.
Shorts cost the same 0.1% per trade; borrow is charged on gross exposure above 1x (no extra short-borrow fee, which flatters shorts)."""
import sys
import numpy as np, pandas as pd
import engine as E

MA = [(1, 20), (1, 50), (1, 100), (1, 200), (5, 20), (10, 50), (20, 100), (50, 200)]
MA4 = [(1, 30), (1, 60), (1, 120), (1, 300), (6, 30), (12, 60), (30, 120), (60, 300), (120, 600)]


def sign_ma(P, f, s):
    fa = P if f == 1 else P.rolling(f).mean()
    sl = P.rolling(s).mean()
    return np.sign(fa - sl).where(sl.notna() & P.notna(), 0.0).fillna(0.0)


def sign_mom(P, L):
    r = P / P.shift(L) - 1
    return np.sign(r).fillna(0.0)


def pf(P, sg, cols):
    """signed 1/N_alive slots over `cols`."""
    B = pd.DataFrame(0.0, index=P.index, columns=P.columns)
    n = P[cols].notna().sum(axis=1).clip(lower=1)
    B[cols] = sg[cols].div(n, axis=0)
    return B.values


def xs(P, cols, L, K):
    """market neutral: long top-K / short bottom-K of `cols` by L-day return, 0.5 gross per side; needs >= 2K+1 ranked coins."""
    r = (P[cols] / P[cols].shift(L) - 1)
    rk_hi = r.rank(axis=1, ascending=False, method="first"); rk_lo = r.rank(axis=1, ascending=True, method="first")
    ok = (r.notna().sum(axis=1) >= 2 * K + 1).astype(float)
    B = pd.DataFrame(0.0, index=P.index, columns=P.columns)
    B[cols] = ((rk_hi <= K) * (0.5 / K) - (rk_lo <= K) * (0.5 / K)).mul(ok, axis=0)
    return B.values


def build(P, kind, univ, p1, p2, crypto):
    p1, p2 = int(p1), int(p2)
    if kind == "xs":
        return xs(P, crypto, p1, p2)
    sg = sign_mom(P, p1) if kind == "tsmom" else sign_ma(P, p1, p2)
    cols = {"crypto": crypto, "all": list(P.columns), "core4": [c for c in ["BTC", "ETH", "SPY", "GLD"] if c in P]}.get(univ, [univ])
    return pf(P, sg, cols)


def base_signal(D, row):
    return build(D["P"], row["kind"], row["univ"], row["p1"], row["p2"], D.get("crypto", D["assets"]))


def run(name, D, specs, daily_dates=None, **kw):
    chunks, rows = [], []
    for (kind, univ, p1, p2) in specs:
        B = build(D["P"], kind, univ, p1, p2, D.get("crypto", D["assets"]))
        r, meta = E.run_grid(D, B, **kw)
        chunks.append(E.to_daily(r, D["dates"], daily_dates) if daily_dates is not None else r)
        for m in meta:
            d = (f"cross-sectional: long top{p2}/short bottom{p2} crypto by {p1}-bar return, 50% gross per side" if kind == "xs" else
                 (f"long if {p1}-bar return>0 else short" if kind == "tsmom" else f"long if SMA({p1})>SMA({p2}) else short") + f" on [{univ}], signed 1/N slots")
            rows.append(dict(kind=kind, univ=univ, p1=p1, p2=p2, **m, desc=f"{name} {d} | {m['lev']} | rebal {m['rebal']}"))
    E.save_family(name, np.concatenate(chunks), pd.DataFrame(rows))


if __name__ == "__main__":
    D = E.load(); cr = D["crypto"]
    E.check_no_lookahead(lambda P: build(P, "ma", "crypto", 10, 50, cr), D)
    E.check_no_lookahead(lambda P: build(P, "xs", "crypto", 30, 2, cr), D)
    E.check_no_lookahead(lambda P: build(P, "tsmom", "all", 90, 0, cr), D)
    rules = [("ma", f, s) for f, s in MA] + [("tsmom", 90, 0), ("tsmom", 30, 0)]
    specs = [(k, u, a, b) for u in D["assets"] + ["crypto", "all", "core4"] for (k, a, b) in rules]
    specs += [("xs", "crypto", L, K) for L in (5, 10, 20, 30, 60, 90, 120) for K in (1, 2, 3)]
    run("LS", D, specs)
    D4 = E.load_4h(); D4["crypto"] = D4["assets"]
    E.check_no_lookahead(lambda P: build(P, "ma", "crypto", 12, 60, list(P.columns)), D4)
    specs4 = [("ma", u, f, s) for u in ["BTC", "ETH", "SOL", "crypto"] for f, s in MA4]
    specs4 += [("xs", "crypto", L, K) for L in (30, 60, 120, 360) for K in (1, 2, 3)]
    run("H4LS", D4, specs4, daily_dates=D["dates"], rebals=E.REBALS_4H, bars_per_day=6)
