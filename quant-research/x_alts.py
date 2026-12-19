"""Extension `alts`: broad point-in-time Binance spot USDT altcoin universe (incl. delisted pairs), daily bars.
Families ALTMOM (long-only cross-sectional momentum), ALTLS (market-neutral momentum / short-term reversal),
ALTTREND (per-coin trend slots). Grid fixed before looking at any result.

Universe: every <X>USDT spot pair in the Binance public archive (793), minus stablecoins/fiat, wrapped/staked/gold tokens,
leveraged tokens (UP/DOWN/BULL/BEAR) and tokenised stocks/ETFs (ticker+"B", listed from 2026-05) -> 588 coins, 196 of them delisted.
Eligible at day t: >= 60 consecutive daily closes up to t (a gap in the data = suspension / token swap -> history restarts,
return across the gap is 0) and in the top N by trailing 30-day median quote volume.
"""
import sys
import numpy as np, pandas as pd
import engine as E

ADIR = f"{E.DATA}/alts"
STABLE = "USDC BUSD TUSD FDUSD DAI PAX USDP EUR GBP AUD UST USTC SUSD AEUR EURI BFUSD BKRW FRAX RLUSD RWUSD USD1 USDE USDS USDSB USDSOLD XUSD U KGST USDEB".split()
WRAP = "WBTC WBETH BETH BNSOL PAXG XAUT".split()
LEVS6 = [("fix", 1, 1), ("fix", 2, 2), ("fix", 3, 3), ("vt", 0.4, 3), ("vt", 0.8, 3), ("vt", 1.2, 3)]
_Q = None  # quote-volume panel, same columns as P; builders slice it to P.index (so truncating P truncates Q)


def load():
    global _Q
    d = pd.read_pickle(f"{ADIR}/raw_panel.pkl")
    P, Q = d["P"], d["Q"]
    syms = set(P.columns)
    first = P.apply(lambda s: s.first_valid_index())
    lev = [s for s in syms if s in ("BULL", "BEAR") or any(s.endswith(x) and s[:-len(x)] in syms for x in ("UP", "DOWN", "BULL", "BEAR"))]
    stock = [s for s in syms if s.endswith("B") and first[s] >= pd.Timestamp("2026-05-01")]
    keep = [s for s in P.columns if s not in set(STABLE + WRAP + lev + stock)]
    P = P[keep].copy(); _Q = Q[keep].where(P.notna())
    R = P.pct_change(fill_method=None).fillna(0.0)
    return dict(dates=P.index, assets=keep, P=P, R=R, tradable=np.ones(P.shape, dtype=np.bool_))


def prep(P):
    Q = _Q.reindex(P.index)
    v = P.notna()
    cs = v.cumsum()
    age = cs - cs.where(~v).ffill().fillna(0)             # consecutive valid closes up to t
    mv = Q.rolling(30, min_periods=30).median()            # trailing 30d median quote volume
    ok = (age >= 60) & mv.notna()
    vrank = mv.where(ok).rank(axis=1, ascending=False, method="first")
    btc = P["BTC"]
    risk_on = (btc > btc.rolling(100, min_periods=100).mean()).astype(float)
    return dict(age=age, mv=mv, vrank=vrank, risk_on=risk_on)


def mom_ret(P, pp, N, L):
    r = (P / P.shift(L) - 1).where((pp["vrank"] <= N) & (pp["age"] >= L + 1))
    return r


def b_mom(P, N, L, K, filt, pp=None):
    pp = pp or prep(P)
    r = mom_ret(P, pp, N, L)
    B = (r.rank(axis=1, ascending=False, method="first") <= K) * (1.0 / K)
    if filt:
        B = B.mul(pp["risk_on"], axis=0)
    return B.values


def b_ls(P, N, L, K, rev, pp=None):
    pp = pp or prep(P)
    r = mom_ret(P, pp, N, L)
    hi = r.rank(axis=1, ascending=False, method="first") <= K
    lo = r.rank(axis=1, ascending=True, method="first") <= K
    ok = (r.notna().sum(axis=1) >= 2 * K + 1).astype(float)
    B = (hi * (0.5 / K) - lo * (0.5 / K)).mul(ok, axis=0)
    return (-B if rev else B).values


def b_trend(P, N, kind, filt, pp=None):
    pp = pp or prep(P)
    if kind == "don":
        e = P >= P.rolling(20, min_periods=20).max()
        x = (P <= P.rolling(10, min_periods=10).min()) | P.isna()
        st = pd.DataFrame(np.where(x, 0.0, np.where(e, 1.0, np.nan)), index=P.index, columns=P.columns).ffill().fillna(0.0)
    else:
        st = (P > P.rolling(int(kind), min_periods=int(kind)).mean()).astype(float)
    B = st.where(pp["vrank"] <= N, 0.0) / N
    if filt:
        B = B.mul(pp["risk_on"], axis=0)
    return B.values


def specs():
    S = {"ALTMOM": [], "ALTLS": [], "ALTTREND": []}
    for N in (20, 50, 100):
        for L in (5, 10, 20, 30, 60, 90):
            for K in (3, 5, 10):
                for f in (0, 1):
                    S["ALTMOM"].append(dict(kind="mom", N=N, L=L, K=K, filt=f,
                        d=f"long top{K} of top{N}-by-30d-median-volume Binance USDT coins by {L}d return, equal weight" + (", only while BTC>SMA100 else cash" if f else "")))
                S["ALTLS"].append(dict(kind="ls", N=N, L=L, K=K, filt=0,
                    d=f"market-neutral momentum: long top{K}/short bottom{K} of top{N}-by-volume coins by {L}d return, 50% gross per side"))
        for L in (1, 3, 5):
            for K in (3, 5, 10):
                S["ALTLS"].append(dict(kind="rev", N=N, L=L, K=K, filt=0,
                    d=f"market-neutral reversal: long bottom{K}/short top{K} of top{N}-by-volume coins by {L}d return, 50% gross per side"))
        for k in ("20", "50", "100", "don"):
            for f in (0, 1):
                S["ALTTREND"].append(dict(kind="trend", N=N, L=k, K=0, filt=f,
                    d=f"each top{N}-by-volume coin " + ("in Donchian state (in at 20d-high close, out at 10d-low close)" if k == "don" else f"above its SMA({k})") + f" gets 1/{N}, rest cash" + (", only while BTC>SMA100" if f else "")))
    return S


def build(P, s, pp=None):
    if s["kind"] == "mom":
        return b_mom(P, s["N"], s["L"], s["K"], s["filt"], pp)
    if s["kind"] in ("ls", "rev"):
        return b_ls(P, s["N"], s["L"], s["K"], s["kind"] == "rev", pp)
    return b_trend(P, s["N"], s["L"], s["filt"], pp)


if __name__ == "__main__":
    D = load(); P = D["P"]
    print("universe", P.shape, D["dates"][0].date(), D["dates"][-1].date())
    S = specs()
    print({k: len(v) for k, v in S.items()})
    tests = [S["ALTMOM"][0], S["ALTMOM"][1], S["ALTMOM"][-1], S["ALTMOM"][-8], S["ALTLS"][0], S["ALTLS"][17], S["ALTLS"][18], S["ALTLS"][-1]] + S["ALTTREND"][:8] + S["ALTTREND"][-8:]
    for cut in (None, int(len(P) * 0.5), int(len(P) * 0.97)):
        for s in tests:
            E.check_no_lookahead(lambda X, s=s: build(X, s), D, cut=cut)
    print("look-ahead check passed for", len(tests), "rule instances x 3 cut points")
    pp = prep(P)
    daily = E.load()["dates"]; pos = daily.get_indexer(D["dates"]); assert (pos >= 0).all()
    for fam, sl in S.items():
        out = np.zeros((len(sl) * 42, len(daily)), dtype=np.float32); rows = []; c = 0
        for s in sl:
            r, meta = E.run_grid(D, build(P, s, pp), levs=LEVS6)
            out[c:c + len(meta), pos] = r; c += len(meta)
            for m in meta:
                rows.append(dict(kind=s["kind"], N=s["N"], L=s["L"], K=s["K"], filt=s["filt"], **m, desc=f"{fam} {s['d']} | {m['lev']} | rebal {m['rebal']}"))
        E.save_family(fam, out, pd.DataFrame(rows))
