"""OHLC panels for the indicator league (high/low needed by ATR, Stochastic, Supertrend, Ichimoku, ADX, SAR).
Coins: Binance raw zips (same files as data.py). SPY/GLD: Yahoo OHLC scaled by adjclose/close.
Output: <DATA>/ind/ohlc.pkl = dict(d=dict(H,L), h4=dict(H,L)) aligned to engine.load()/load_4h() and
consistent with their close panels (H >= C >= L enforced; missing bars get H=L=C)."""
import glob, io, json, os, zipfile
import numpy as np, pandas as pd
import engine as E


def klines_hl(sym, iv):
    rows = []
    for f in sorted(glob.glob(f"{E.DATA}/raw/{sym}USDT-{iv}-*.zip")):
        with zipfile.ZipFile(f) as z:
            raw = z.read(z.namelist()[0]).decode()
        if raw[:4] == "open":
            raw = raw.split("\n", 1)[1]
        rows.append(pd.read_csv(io.StringIO(raw), header=None, usecols=[0, 2, 3, 4]))
    d = pd.concat(rows)
    ts = d[0].astype("int64")
    ts = np.where(ts > 10**14, ts // 1000, ts)
    d = pd.DataFrame({"h": d[2].values.astype(float), "l": d[3].values.astype(float), "c": d[4].values.astype(float)},
                     index=pd.to_datetime(ts, unit="ms"))
    return d[~d.index.duplicated(keep="last")].sort_index()


def yahoo_hl(sym):
    j = json.load(open(f"{E.DATA}/trad/{sym}.json"))["chart"]["result"][0]
    idx = pd.to_datetime(j["timestamp"], unit="s").normalize()
    q = j["indicators"]["quote"][0]
    d = pd.DataFrame({"h": q["high"], "l": q["low"], "c": q["close"],
                      "a": j["indicators"]["adjclose"][0]["adjclose"]}, index=idx, dtype=float).dropna()
    d = d[~d.index.duplicated(keep="last")]
    k = d["a"] / d["c"]
    return pd.DataFrame({"h": d["h"] * k, "l": d["l"] * k, "c": d["a"]})


def align(P, hl):
    """P: close panel (engine). hl: dict sym -> DataFrame(h,l,c). Returns H, L panels on P's index."""
    H = pd.DataFrame(index=P.index, columns=P.columns, dtype=float)
    L = H.copy()
    for c in P:
        x = hl[c].reindex(P.index)
        ok = x["c"].notna() & P[c].notna() & ((x["c"] / P[c] - 1).abs() < 1e-6)
        print(c, "bars", int(P[c].notna().sum()), "with own H/L", int(ok.sum()))
        H[c] = np.where(ok, x["h"], P[c])
        L[c] = np.where(ok, x["l"], P[c])
        H[c] = np.maximum(H[c], P[c]); L[c] = np.minimum(L[c], P[c])
        H.loc[P[c].isna(), c] = np.nan; L.loc[P[c].isna(), c] = np.nan
    return H, L


def main():
    D, D4 = E.load(), E.load_4h()
    hl_d = {c: klines_hl(c, "1d") for c in D["crypto"]}
    hl_d.update({c: yahoo_hl(c) for c in D["trad"]})
    Hd, Ld = align(D["P"], hl_d)
    H4, L4 = align(D4["P"], {c: klines_hl(c, "4h") for c in D4["assets"]})
    os.makedirs(f"{E.DATA}/ind", exist_ok=True)
    pd.to_pickle(dict(d=dict(H=Hd, L=Ld), h4=dict(H=H4, L=L4)), f"{E.DATA}/ind/ohlc.pkl")
    for nm, (P, H, L) in {"daily": (D["P"], Hd, Ld), "4h": (D4["P"], H4, L4)}.items():
        print(nm, "median (H-L)/C:", ((H - L) / P).median().round(4).to_dict())


if __name__ == "__main__":
    main()
