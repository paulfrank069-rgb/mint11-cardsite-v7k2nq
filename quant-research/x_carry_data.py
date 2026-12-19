"""Build the funding/perp panel for the carry extension -> <DATA>/carry/carry.pkl
Daily funding for calendar day d = sum of funding payments stamped in (d 00:00, d+1 00:00] UTC
(i.e. the payments a position held from close d-1 to close d is exposed to)."""
import glob, io, zipfile, numpy as np, pandas as pd
import engine as E
DL = f"{E.DATA}/carry/dl"
COINS = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "TRX", "LINK", "AVAX"]

def read(f, cols):
    with zipfile.ZipFile(f) as z:
        raw = z.read(z.namelist()[0]).decode()
    if not raw[:1].isdigit():
        raw = raw.split("\n", 1)[1]
    return pd.read_csv(io.StringIO(raw), header=None, usecols=cols)

def main():
    cal = E.load()["dates"]
    F, PP, raw8 = {}, {}, {}
    for c in COINS:
        d = pd.concat([read(f, [0, 1, 2]) for f in sorted(glob.glob(f"{DL}/{c}USDT-fundingRate-*.zip"))])
        ts = d[0].astype("int64"); ts = np.where(ts > 10**14, ts // 1000, ts)
        s = pd.Series(d[2].values.astype(float), index=pd.to_datetime(ts, unit="ms"))
        s = s[~s.index.duplicated()].sort_index()
        raw8[c] = s
        day = (s.index - pd.Timedelta(hours=1)).normalize()   # 00:00 payment belongs to the previous day
        f = s.groupby(day).sum()
        cnt = s.groupby(day).count()
        f = f.reindex(cal)
        f[(cal < f.first_valid_index()) | (cal > f.last_valid_index())] = np.nan
        F[c] = f.where(f.notna() | (cal < day.min()) | (cal > day.max()), 0.0)
        k = pd.concat([read(f_, [0, 4]) for f_ in sorted(glob.glob(f"{DL}/{c}USDT-1d-*.zip"))])
        ts = k[0].astype("int64"); ts = np.where(ts > 10**14, ts // 1000, ts)
        p = pd.Series(k[4].values.astype(float), index=pd.to_datetime(ts, unit="ms"))
        p = p[~p.index.duplicated(keep="last")].sort_index().reindex(cal)
        PP[c] = p.ffill().where((cal >= p.first_valid_index()) & (cal <= p.last_valid_index()))
        print(c, "funding", day.min().date(), day.max().date(), "n", len(s), "per-day counts", cnt.value_counts().to_dict(),
              "| perp", p.first_valid_index().date(), p.last_valid_index().date(), "missing days", int(p[p.first_valid_index():].isna().sum()))
    pd.to_pickle(dict(F=pd.DataFrame(F), PP=pd.DataFrame(PP), raw8=raw8, coins=COINS), f"{E.DATA}/carry/carry.pkl")

if __name__ == "__main__":
    main()
