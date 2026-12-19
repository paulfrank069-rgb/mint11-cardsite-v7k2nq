"""Extension `lev`: leverage above 3x (5x/10x/20x, as on perps) with intrabar liquidation check.
Families LEVH4 (long-only 4h trend, fam_h4 H4TREND grid) and LEVLS (long/short 4h trend, fam_ls specs4), close-only ruin (engine).
LEVH4IB / LEVLSIB: same configs, but the account is wiped at the first 4h bar whose worst-case intrabar loss >= 80% of equity.
Intrabar worst case for bar t = sum_j held_j(t-1) * (low_j(t)/close_j(t-1)-1 for longs, high_j(t)/close_j(t-1)-1 for shorts).
`_simw` is a copy of engine._sim that additionally returns that series (asserted identical to engine.run_grid returns,
and to live.trace held-weights on sample configs)."""
import glob, io, os, sys, time, zipfile
import numpy as np, pandas as pd
from numba import njit, prange
import engine as E, fam_h4, fam_ls, live

LEVS = [("fix", L, L) for L in (3, 5, 10, 20)] + [("vt", t, c) for t in (0.6, 1.2, 2.0, 3.0, 5.0) for c in (5, 10, 20)]
SP = "/tmp/claude-0/s/116613119492/scratchpad/lev"


def hilo(sym):
    rows = []
    for f in sorted(glob.glob(f"{E.DATA}/raw/{sym}USDT-4h-*.zip")):
        with zipfile.ZipFile(f) as z:
            raw = z.read(z.namelist()[0]).decode()
        if raw[:4] == "open":
            raw = raw.split("\n", 1)[1]
        rows.append(pd.read_csv(io.StringIO(raw), header=None, usecols=[0, 2, 3, 4]))
    d = pd.concat(rows)
    ts = d[0].astype("int64").values
    ts = np.where(ts > 10**14, ts // 1000, ts)
    d.index = pd.to_datetime(ts, unit="ms")
    d = d[~d.index.duplicated(keep="last")].sort_index()
    return d[2].astype(float), d[3].astype(float), d[4].astype(float)


def excursions(D4):
    H = D4["P"]; prev = H.shift(1)
    xl = pd.DataFrame(0.0, index=H.index, columns=H.columns); xs = xl.copy()
    for c in H.columns:
        hi, lo, cl = hilo(c)
        assert np.allclose(cl.reindex(H.index).dropna(), H[c][cl.reindex(H.index).notna()])
        xl[c] = (lo.reindex(H.index) / prev[c] - 1).fillna(0.0)
        xs[c] = (hi.reindex(H.index) / prev[c] - 1).fillna(0.0)
    # worst case can never be better than the close-to-close move
    R = D4["R"]
    return np.minimum(xl.values, R.values), np.maximum(xs.values, R.values)


@njit(cache=True)
def _simw(R, B, tradable, rb, mode, p1, cap, vol_win, ann, fee, borrow_bar, XL, XS, ibthr):
    T, N = R.shape
    out = np.zeros(T); worst = np.zeros(T)
    pos = np.zeros(N); tgt = np.zeros(N); pending = np.zeros(N, dtype=np.bool_)
    have = False; dead = False; sampled_prev = False
    for t in range(T):
        if dead:
            continue
        pnl = 0.0; gross = 0.0; w = 0.0
        for j in range(N):
            pnl += pos[j] * R[t, j]
            gross += abs(pos[j])
            w += pos[j] * (XL[t, j] if pos[j] > 0 else XS[t, j])
        worst[t] = w
        if gross > 1.0:
            pnl -= (gross - 1.0) * borrow_bar
        eq = 1.0 + pnl
        if eq <= 1e-6 or w <= ibthr:
            out[t] = -1.0; dead = True
            continue
        for j in range(N):
            pos[j] = pos[j] * (1.0 + R[t, j]) / eq
        if sampled_prev:
            for j in range(N):
                pending[j] = True
        cost = 0.0
        if have:
            for j in range(N):
                if pending[j] and tradable[t, j]:
                    cost += abs(tgt[j] - pos[j]) * fee
                    pos[j] = tgt[j]; pending[j] = False
        out[t] = eq * (1.0 - cost) - 1.0
        sampled_prev = rb[t]
        if rb[t]:
            g = 0.0
            for j in range(N):
                g += abs(B[t, j])
            scale = 0.0
            if g > 1e-12:
                if mode == 0:
                    scale = p1
                else:
                    if t >= vol_win:
                        m = 0.0; s2 = 0.0
                        for k in range(t - vol_win + 1, t + 1):
                            x = 0.0
                            for j in range(N):
                                x += B[t, j] * R[k, j]
                            m += x; s2 += x * x
                        m /= vol_win
                        var = s2 / vol_win - m * m
                        vol = np.sqrt(max(var, 0.0) * ann)
                        scale = p1 / vol if vol > 1e-9 else 0.0
                if scale * g > cap:
                    scale = cap / g
            for j in range(N):
                tgt[j] = B[t, j] * scale
            have = True
    return out, worst


@njit(parallel=True, cache=True)
def _gridw(R, B, tradable, rbs, modes, p1s, caps, vol_win, ann, fee, borrow_bar, XL, XS, ibthr):
    nl = len(modes); C = nl * rbs.shape[0]; T = R.shape[0]
    out = np.zeros((C, T), dtype=np.float32); wo = np.zeros((C, T), dtype=np.float32)
    for c in prange(C):
        r, w = _simw(R, B, tradable, rbs[c // nl], modes[c % nl], p1s[c % nl], caps[c % nl], vol_win, ann, fee, borrow_bar, XL, XS, ibthr)
        out[c] = r.astype(np.float32); wo[c] = w.astype(np.float32)
    return out, wo


def gridw(D, B, XL, XS, ibthr):
    B = np.nan_to_num(np.asarray(B, dtype=np.float64))
    rbs = np.array([E.rebal_mask(D["dates"], r) for r in ("BAR", "D4H")])
    modes = np.array([0 if l[0] == "fix" else 1 for l in LEVS]); p1s = np.array([float(l[1]) for l in LEVS]); caps = np.array([float(l[2]) for l in LEVS])
    return _gridw(D["R"].values, B, D["tradable"], rbs, modes, p1s, caps, 180, E.ANN * 6, E.FEE, E.BORROW / E.ANN / 6, XL, XS, ibthr)


def daily_min(W, dates_bar, daily_dates):
    codes, uniq = pd.factorize(dates_bar.normalize())
    agg = np.zeros((W.shape[0], len(uniq)), dtype=np.float32)
    np.minimum.at(agg.T, codes, W.T)
    out = np.zeros((W.shape[0], len(daily_dates)), dtype=np.float32)
    pos = daily_dates.get_indexer(uniq); ok = pos >= 0
    out[:, pos[ok]] = agg[:, ok]
    return out


def main():
    D4 = E.load_4h(); D4["crypto"] = D4["assets"]; dd = E.load()["dates"]
    XL, XS = excursions(D4)
    print("4h bars", D4["R"].shape, D4["dates"][0], D4["dates"][-1])
    print("worst long excursion per coin:", dict(zip(D4["assets"], XL.min(0).round(3))))
    print("worst short excursion per coin:", dict(zip(D4["assets"], XS.max(0).round(3))))
    rules, univs = fam_h4.grid("H4TREND")
    sig = {"LEVH4": [], "LEVLS": []}
    for rule, p in rules:
        for u in univs:
            sig["LEVH4"].append((lambda P, rule=rule, u=u, p=p: fam_h4.build(P, rule, u, **p),
                                 dict(rule=rule, univ=u, fast=p.get("fast"), slow=p.get("slow"), n=p.get("n")),
                                 f"{fam_h4.rule_desc(rule, p)} | {fam_h4.UNIV_DESC[u]}"))
    specs4 = [("ma", u, f, s) for u in ["BTC", "ETH", "SOL", "crypto"] for f, s in fam_ls.MA4]
    specs4 += [("xs", "crypto", L, K) for L in (30, 60, 120, 360) for K in (1, 2, 3)]
    for kind, u, p1, p2 in specs4:
        d = (f"cross-sectional: long top{p2}/short bottom{p2} crypto by {p1}-bar return, 50% gross per side" if kind == "xs"
             else f"long if SMA({p1})>SMA({p2}) else short on [{u}], signed 1/N slots")
        sig["LEVLS"].append((lambda P, kind=kind, u=u, p1=p1, p2=p2: fam_ls.build(P, kind, u, p1, p2, list(P.columns)),
                             dict(kind=kind, univ=u, p1=p1, p2=p2), "4h L/S " + d))
    for fam, lst in sig.items():
        t0 = time.time(); ch, chib, chw, rows = [], [], [], []
        for si, (bf, par, base) in enumerate(lst):
            E.check_no_lookahead(bf, D4)
            B = bf(D4["P"])
            rb, meta = E.run_grid(D4, B, levs=LEVS, rebals=E.REBALS_4H, bars_per_day=6)
            r2, w = gridw(D4, B, XL, XS, -1e9)
            assert np.abs(rb - r2).max() == 0.0, "my sim != engine"
            if si % 20 == 0:  # cross-check held weights against live.trace (pure python); live.trace sums B unsigned-ly only for long-only
                k = si % len(LEVS); l = LEVS[k]
                if fam == "LEVH4":
                    tr = live.trace(D4, B, l[0], l[1], l[2], "BAR", bars_per_day=6)
                    h = tr["held"].values
                    wt = np.zeros(len(h)); wt[1:] = (h[:-1] * np.where(h[:-1] > 0, XL[1:], XS[1:])).sum(1)
                    alive = np.cumsum(tr["rets"] <= -1) == 0
                    assert np.abs(tr["rets"] - r2[k]).max() < 1e-5 and np.abs(wt - w[k])[alive].max() < 1e-4, "trace mismatch"
            rib, _ = gridw(D4, B, XL, XS, -0.8)
            ch.append(E.to_daily(rb, D4["dates"], dd)); chib.append(E.to_daily(rib, D4["dates"], dd)); chw.append(daily_min(w, D4["dates"], dd))
            for m in meta:
                rows.append(dict(family=fam, sig=si, **par, **m, desc=f"{base} | {m['lev']} | rebal {m['rebal']}"))
        cfg = pd.DataFrame(rows)
        E.save_family(fam, np.concatenate(ch), cfg)
        cib = cfg.copy(); cib["family"] = fam + "IB"; cib["desc"] = cib["desc"] + " | wiped at first intrabar loss >= 80%"
        E.save_family(fam + "IB", np.concatenate(chib), cib)
        np.save(f"{SP}/{fam}_worst.npy", np.concatenate(chw))
        print(fam, len(lst), "signals", len(cfg), "configs; look-ahead passed for all; engine==mine;", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
