"""Build price panels from raw downloads.

Crypto: Binance spot klines (public archive bucket), daily + 4h.
SPY / GLD: Yahoo Finance adjusted close (dividends reinvested).
Output: <DATA>/panel.pkl  with daily calendar panel and 4h crypto panel.
"""
import glob, io, json, os, sys, zipfile
import numpy as np, pandas as pd

DATA = os.environ.get("QDATA", "/tmp/claude-0/s/116613119492/scratchpad/data")
CRYPTO = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]  # top-10 ex-stables (hindsight list)
LEGACY = ["LTC", "BCH", "EOS", "XLM"]  # extra coins for the survivorship check
TRAD = ["SPY", "GLD"]
END = pd.Timestamp("2026-12-17")


def klines(sym, iv):
    rows = []
    for f in sorted(glob.glob(f"{DATA}/raw/{sym}USDT-{iv}-*.zip")):
        with zipfile.ZipFile(f) as z:
            raw = z.read(z.namelist()[0]).decode()
        if raw[:4] == "open":
            raw = raw.split("\n", 1)[1]
        d = pd.read_csv(io.StringIO(raw), header=None, usecols=[0, 4])
        rows.append(d)
    d = pd.concat(rows)
    ts = d[0].astype("int64")
    ts = np.where(ts > 10**14, ts // 1000, ts)  # 2025+ files are in microseconds
    s = pd.Series(d[4].values.astype(float), index=pd.to_datetime(ts, unit="ms"))
    return s[~s.index.duplicated(keep="last")].sort_index()


def yahoo(sym):
    j = json.load(open(f"{DATA}/trad/{sym}.json"))["chart"]["result"][0]
    idx = pd.to_datetime(j["timestamp"], unit="s").normalize()
    s = pd.Series(j["indicators"]["adjclose"][0]["adjclose"], index=idx, dtype=float).dropna()
    return s[~s.index.duplicated(keep="last")]


def main():
    cal = pd.date_range("2010-01-04", END, freq="D")
    daily, h4 = {}, {}
    for c in CRYPTO + LEGACY:
        daily[c] = klines(c, "1d")
        h4[c] = klines(c, "4h")
    P = pd.DataFrame(daily).reindex(cal)
    # a coin is "alive" between first and last print; small gaps (exchange outages) are ffilled
    for c in P:
        s = P[c]
        P[c] = s.ffill().where((s.index >= s.first_valid_index()) & (s.index <= s.last_valid_index()))
    tr = pd.DataFrame({t: yahoo(t) for t in TRAD})
    tr = tr[tr.index <= END]
    tday = pd.Series(cal.isin(tr.index), index=cal)
    P = pd.concat([P, tr.reindex(cal).ffill()], axis=1)
    H = pd.DataFrame(h4)
    H = H[H.index < END + pd.Timedelta(days=1)]
    H = H.reindex(pd.date_range(H.index[0], H.index[-1], freq="4h"))
    for c in H:
        s = H[c]
        H[c] = s.ffill().where((s.index >= s.first_valid_index()) & (s.index <= s.last_valid_index()))
    pd.to_pickle({"P": P, "tday": tday, "H": H, "crypto": CRYPTO, "legacy": LEGACY, "trad": TRAD}, f"{DATA}/panel.pkl")
    print(P.apply(lambda s: s.first_valid_index()).to_string())
    print(P.tail(3).round(2).to_string())
    print("4h bars", H.shape, H.index[0], H.index[-1])


if __name__ == "__main__":
    main()
