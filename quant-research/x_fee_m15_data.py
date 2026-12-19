"""Build the 15m spot panel (BTC ETH SOL vs USDT) from Binance archive zips -> <DATA>/fee/panel_m15.pkl"""
import glob, io, zipfile
import numpy as np, pandas as pd
import engine

DIR = f"{engine.DATA}/fee"
COINS = ["BTC", "ETH", "SOL"]
END = pd.Timestamp("2026-12-17")


def klines(sym):
    rows = []
    for f in sorted(glob.glob(f"{DIR}/raw/{sym}USDT-15m-*.zip")):
        with zipfile.ZipFile(f) as z:
            raw = z.read(z.namelist()[0]).decode()
        if raw[:4] == "open":
            raw = raw.split("\n", 1)[1]
        rows.append(pd.read_csv(io.StringIO(raw), header=None, usecols=[0, 4]))
    d = pd.concat(rows)
    ts = d[0].astype("int64")
    ts = np.where(ts > 10**14, ts // 1000, ts)
    s = pd.Series(d[4].values.astype(float), index=pd.to_datetime(ts, unit="ms"))
    return s[~s.index.duplicated(keep="last")].sort_index()


if __name__ == "__main__":
    H = pd.DataFrame({c: klines(c) for c in COINS})
    H = H[H.index < END + pd.Timedelta(days=1)]
    raw_n = H.notna().sum()
    H = H.reindex(pd.date_range(H.index[0], H.index[-1], freq="15min"))
    for c in H:
        s = H[c]
        H[c] = s.ffill().where((s.index >= s.first_valid_index()) & (s.index <= s.last_valid_index()))
    pd.to_pickle(H, f"{DIR}/panel_m15.pkl")
    print(H.shape, H.index[0], H.index[-1])
    print(pd.DataFrame({"first": H.apply(lambda s: s.first_valid_index()), "raw_bars": raw_n, "filled_gaps": H.notna().sum() - raw_n}))
    h1 = pd.read_pickle(f"{engine.DATA}/h1/panel_h1.pkl")[COINS]
    x = H.reindex(h1.index + pd.Timedelta(minutes=45)); x.index = h1.index
    print("max rel diff vs 1h panel closes:", ((x / h1 - 1).abs().max()).round(6).to_dict())
    print("max abs 15m return:", H.pct_change(fill_method=None).abs().max().round(3).to_dict())
