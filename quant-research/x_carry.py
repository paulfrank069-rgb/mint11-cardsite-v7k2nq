"""Extension `carry`: perp funding carry (delta-neutral) and funding-timed directional spot strategies.
Grid is fixed here before any result was looked at."""
import itertools, numpy as np, pandas as pd
import engine as E, wf

COINS = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]
N = len(COINS)
CARRY_LEVS = [("fix", 1, 1), ("fix", 2, 2), ("fix", 3, 3), ("vt", 0.1, 3), ("vt", 0.2, 3), ("vt", 0.4, 3)]


def panels():
    d = pd.read_pickle(f"{E.DATA}/carry/carry.pkl")
    D0 = E.load(COINS)
    S, PP, F = D0["P"], d["PP"][COINS], d["F"][COINS]
    # combined "price" frame used by the signal builders and by the look-ahead test:
    # [spot close | perp close | daily funding sum]
    X = pd.concat([S.add_prefix("S_"), PP.add_prefix("P_"), F.add_prefix("F_")], axis=1)
    # CARRY instruments: 10 spot + 10 perp. Perp LONG return = price return - funding (a short earns +funding).
    # Funding after the last archive day (2026-11-30) is unknown -> 0 (signals go flat there anyway).
    Rp = PP.pct_change(fill_method=None).fillna(0.0) - F.fillna(0.0)
    R = pd.concat([D0["R"].add_prefix("S_"), Rp.add_prefix("P_")], axis=1)
    P2 = pd.concat([S.add_prefix("S_"), PP.add_prefix("P_")], axis=1)
    Dc = dict(dates=S.index, R=R, P=P2, tradable=np.ones(R.shape, dtype=np.bool_))
    return X, Dc, D0


def split(X):
    S = X[[f"S_{c}" for c in COINS]].values
    PP = X[[f"P_{c}" for c in COINS]].values
    F = X[[f"F_{c}" for c in COINS]]
    return S, PP, F


def build_carry(X, Fd, sel, thr):
    """spot-long / perp-short in coins chosen by trailing Fd-day mean funding (annualised = mean daily * 365)."""
    S, PP, F = split(X)
    tf = F.rolling(Fd, min_periods=Fd).mean().values * 365.0
    ok = np.isfinite(tf) & np.isfinite(S) & np.isfinite(PP) & (tf > thr)
    sc = np.where(ok, tf, -np.inf)
    T = len(X)
    W = np.zeros((T, N))
    if sel == "all":
        W[ok] = 1.0
    else:
        k = 1 if sel == "top1" else 3
        order = np.argsort(-sc, axis=1, kind="stable")[:, :k]
        rows = np.repeat(np.arange(T), k)
        W[rows, order.ravel()] = 1.0
        W[~ok] = 0.0
    n = W.sum(1, keepdims=True)
    W = np.divide(W, n, out=np.zeros_like(W), where=n > 0) * 0.5
    return np.hstack([W, -W])


def build_funddir(X, Fd, side, filt, uni):
    """spot long-only: long when trailing Fd-day mean funding is below/above its own trailing 90-day median."""
    S, PP, F = split(X)
    tf = F.rolling(Fd, min_periods=Fd).mean()
    med = tf.rolling(90, min_periods=90).median()
    on = ((tf < med) if side == "below" else (tf > med)).values & np.isfinite(S)
    if filt == "sma100":
        Sd = pd.DataFrame(S)
        on &= (Sd > Sd.rolling(100, min_periods=100).mean()).values
    W = np.zeros(S.shape)
    if uni == "ALL10":
        W = on / float(N)              # fixed 1/N slots, unused slots stay in cash
    else:
        j = COINS.index(uni)
        W[:, j] = on[:, j]
    return W


def main():
    X, Dc, D0 = panels()
    Xd = dict(P=X)
    # ---------- CARRY
    rets, cfg = [], []
    for Fd, sel, thr in itertools.product([3, 7, 14, 30], ["all", "top1", "top3"], [0.0, 0.10, 0.20]):
        E.check_no_lookahead(lambda P: build_carry(P, Fd, sel, thr), Xd)
        B = build_carry(X, Fd, sel, thr)
        r, meta = E.run_grid(Dc, B, levs=CARRY_LEVS)
        act = (np.abs(B).sum(1) > 0)[X.index >= "2020-01-01"].mean()
        for m in meta:
            m.update(F=Fd, sel=sel, thr=thr, frac_active=act,
                     desc=f"CARRY long spot/short perp, {sel} coins with trailing {Fd}d funding > {thr:.0%} ann, 0.5 gross per leg | {m['rebal']} | {m['lev']}")
        rets.append(r); cfg += meta
    E.save_family("CARRY", np.vstack(rets), pd.DataFrame(cfg))
    # ---------- FUNDDIR
    rets, cfg = [], []
    for Fd, side, filt, uni in itertools.product([3, 7, 14], ["below", "above"], ["sma100", "none"], ["BTC", "ETH", "ALL10"]):
        E.check_no_lookahead(lambda P: build_funddir(P, Fd, side, filt, uni), Xd)
        B = build_funddir(X, Fd, side, filt, uni)
        r, meta = E.run_grid(D0, B)
        for m in meta:
            m.update(F=Fd, side=side, filt=filt, uni=uni,
                     desc=f"FUNDDIR long spot {uni} when trailing {Fd}d funding {side} own 90d median, filter {filt} | {m['rebal']} | {m['lev']}")
        rets.append(r); cfg += meta
    E.save_family("FUNDDIR", np.vstack(rets), pd.DataFrame(cfg))
    print("look-ahead checks passed for all 72 base signals")
    g, ceil = wf.run_spaces(["CARRY", "FUNDDIR"], out_csv="results_carry.csv", pooled="CARRY_ALL")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); pd.set_option("display.max_colwidth", 200)
    print(g.round(3).to_string(index=False))
    print(ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
    print(ceil[["family", "desc_dd50"]].to_string(index=False))
    g.to_csv("results_carry_summary.csv", index=False); ceil.to_csv("results_carry_ceiling.csv", index=False)


if __name__ == "__main__":
    main()
