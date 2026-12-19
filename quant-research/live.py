"""Independent pure-python re-implementation of the engine loop that also records positions.
Used (a) to cross-check engine._sim and (b) to print today's target weights for a config."""
import importlib
import numpy as np, pandas as pd
import engine as E

MOD = {"ROT": "fam_rot", "RP": "fam_rp", "TREND": "fam_trend", "TRENDPF": "fam_trendpf", "MR": "fam_mr",
       "H4TREND": "fam_h4", "H4MR": "fam_h4"}


def trace(D, B, lev_mode, lev_p, lev_cap, rebal, vol_win=30, bars_per_day=1):
    R = D["R"].values; T, N = R.shape
    B = np.nan_to_num(np.asarray(B, float))
    code = "D4H" if (bars_per_day > 1 and rebal == "D") else rebal
    rb = E.rebal_mask(D["dates"], code)
    vw, ann = vol_win * bars_per_day, E.ANN * bars_per_day
    bb = E.BORROW / E.ANN / bars_per_day
    pos = np.zeros(N); tgt = np.zeros(N); pend = np.zeros(N, bool)
    have = False; prev = False; out = np.zeros(T); POS = np.zeros((T, N)); last_sample = None
    for t in range(T):
        gross = np.abs(pos).sum()
        eq = 1 + pos @ R[t] - max(gross - 1, 0) * bb
        if eq <= 1e-6:
            out[t] = -1; break
        pos = pos * (1 + R[t]) / eq
        if prev:
            pend[:] = True
        cost = 0.0
        if have:
            m = pend & D["tradable"][t]
            cost = np.abs(tgt[m] - pos[m]).sum() * E.FEE
            pos[m] = tgt[m]; pend[m] = False
        out[t] = eq * (1 - cost) - 1
        prev = rb[t]
        if rb[t]:
            g = np.abs(B[t]).sum(); scale = 0.0
            if g > 1e-12:
                if lev_mode == "fix":
                    scale = lev_p
                elif t >= vw:
                    x = R[t - vw + 1:t + 1] @ B[t]
                    vol = np.sqrt(max(x.var(), 0) * ann)
                    scale = lev_p / vol if vol > 1e-9 else 0.0
                if scale * g > lev_cap:
                    scale = lev_cap / g
            tgt = B[t] * scale; have = True; last_sample = D["dates"][t]
        POS[t] = pos
    return dict(rets=out, held=pd.DataFrame(POS, index=D["dates"], columns=D["assets"]),
                target=pd.Series(tgt, index=D["assets"]), last_sample=last_sample, pending=bool(prev))


def rebuild(row):
    """row: cfg row (dict/Series incl. 'family'). Returns (D, B, bars_per_day)."""
    mod = importlib.import_module(MOD[row["family"]])
    h4 = row["family"].startswith("H4")
    D = E.load_4h() if h4 else E.load()
    return D, mod.base_signal(D, dict(row)), (6 if h4 else 1)


def trace_cfg(row):
    D, B, bpd = rebuild(row)
    tr = trace(D, B, row["lev_mode"], float(row["lev_p"]), float(row["lev_cap"]), row["rebal"], bars_per_day=bpd)
    tr["D"] = D
    return tr
