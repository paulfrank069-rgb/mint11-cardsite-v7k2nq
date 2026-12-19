"""Realism check for the EVLIST (new-listing) rules: trade them on the Binance USD-M perp instead of spot.
A listing event is only taken if the coin's perp already had funding prints by the signal day (so a short is actually possible),
and the perp's realised funding is charged/credited (R_perp ~ R_spot - funding; perp-spot basis moves are NOT modelled).
Saves family EVLISTP (same 36 specs x 6 leverage variants)."""
import glob, os, re, zipfile, io
import numpy as np, pandas as pd
import engine as E, x_alts as A, x_event as X

FD = f"{E.DATA}/event"


def perp_data(P):
    mp = pd.read_csv(f"{FD}/map.csv", index_col=0).iloc[:, 0]
    F = pd.DataFrame(0.0, index=P.index, columns=P.columns); start = {}
    for c, s in mp.items():
        keys = re.findall(rf"{s}-fundingRate-(\d{{4}}-\d{{2}})\.zip<", open(f"{FD}/lst/{s}.xml").read())
        if not keys: continue
        m0 = pd.Timestamp(min(keys) + "-01"); fr = []
        for f in glob.glob(f"{FD}/fund/{s}-fundingRate-*.zip"):
            try:
                z = zipfile.ZipFile(f); d = pd.read_csv(z.open(z.namelist()[0]))
            except Exception:
                continue
            fr.append(d)
        if fr:
            d = pd.concat(fr); t = pd.to_datetime(d["calc_time"], unit="ms").dt.normalize()
            x = d["last_funding_rate"].astype(float).groupby(t.values).sum()
            F[c] = x.reindex(P.index).fillna(0.0)
            start[c] = min(x.index.min(), m0) if x.index.min().strftime("%Y-%m") == min(keys) else m0
        else:
            start[c] = m0
    return F, pd.Series(start)


def build(P, s, pp, ok):
    ev, prio = X.ev_list(P, pp, s["d"])
    ev = ev & ok
    return X.alloc(ev, prio, np.zeros(ev.shape, dtype=np.bool_), pp["valid"].values, int(s["h"]), s["S"], float(s["side"]))


if __name__ == "__main__":
    D = A.load(); P = D["P"]; pp = X.prep(P)
    F, start = perp_data(P)
    ok = np.zeros(P.shape, dtype=np.bool_)
    for j, c in enumerate(P.columns):
        if c in start.index: ok[:, j] = P.index >= start[c]
    first = P.apply(lambda s: s.first_valid_index())
    nl = [c for c in P.columns if pp["newrun"][c].any()]
    lag = pd.Series({c: (start[c] - first[c]).days if c in start.index else np.nan for c in nl})
    yr = first[nl].dt.year
    tab = pd.DataFrame(dict(listings=yr.value_counts().sort_index(),
                            perp_by_day1=(lag <= 0).groupby(yr).sum(), perp_by_day7=(lag <= 6).groupby(yr).sum(), perp_ever=lag.notna().groupby(yr).sum()))
    print("new USDT spot listings and availability of a Binance USD-M perp:"); print(tab.to_string())
    # funding actually paid over the first 30 days after spot listing where the perp existed
    f30 = pd.Series({c: F[c].loc[first[c]:first[c] + pd.Timedelta(days=30)].sum() for c in nl if lag.get(c, 9e9) <= 6})
    print("sum of funding over first 30d of listing (short RECEIVES if >0): mean %.4f median %.4f p10 %.4f min %.4f, n=%d" % (f30.mean(), f30.median(), f30.quantile(0.1), f30.min(), len(f30)))
    print(pd.DataFrame(dict(mean=f30.groupby(first[f30.index].dt.year).mean(), median=f30.groupby(first[f30.index].dt.year).median(), min=f30.groupby(first[f30.index].dt.year).min())).round(4).to_string())
    D2 = dict(D); D2["R"] = D["R"] - F
    daily = E.load()["dates"]; pos = daily.get_indexer(D["dates"])
    for name, fee in (("EVLISTP", None),):
        sl = X.specs()["EVLIST"]
        out = np.zeros((len(sl) * 6, len(daily)), dtype=np.float32); rows = []; c = 0
        for s in sl:
            r, meta = E.run_grid(D2, build(P, s, pp, ok), levs=X.LEVS6, rebals=["D"])
            out[c:c + 6, pos] = r; c += 6
            for m in meta:
                rows.append(dict({k: v for k, v in s.items() if k != "desc"}, **m, desc=f"EVLISTP [on USD-M perp, only if perp listed, funding charged] {s['desc']} | {m['lev']} | rebal D"))
        E.save_family(name, out, pd.DataFrame(rows))
    pd.to_pickle(dict(F=F, start=start, ok=ok), f"{FD}/perp.pkl")
