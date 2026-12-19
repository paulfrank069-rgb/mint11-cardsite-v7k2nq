"""Fetch Yahoo daily adjusted closes for the `stocks` extension and build the wide panel.
Ticker lists were written down BEFORE any data was fetched (2026-12-19) -> survivorship / hindsight bias."""
import json, os, subprocess, sys, time
import numpy as np, pandas as pd
import engine as E

DIR = f"{E.DATA}/stocks"
os.makedirs(DIR, exist_ok=True)
STOCKS = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD", "NFLX", "AVGO", "ORCL", "CRM", "ADBE", "INTC", "CSCO",
          "QCOM", "MU", "AMAT", "ASML", "TSM",
          "JPM", "BAC", "GS", "MS", "WFC", "C", "V", "MA", "BRK-B",
          "XOM", "CVX", "COP", "OXY", "SLB",
          "UNH", "JNJ", "LLY", "PFE", "MRK", "ABBV", "TMO",
          "WMT", "COST", "HD", "MCD", "KO", "PEP", "NKE", "DIS", "SBUX", "PG",
          "BA", "CAT", "GE",
          "COIN", "MSTR", "PLTR", "SHOP", "UBER", "SMCI"]
ETFS = ["SPY", "QQQ", "IWM", "TLT", "GLD", "SLV", "USO", "XLE", "XLF", "XLK"]
LEV = ["TQQQ", "SQQQ", "UPRO", "SOXL"]
END = pd.Timestamp("2026-12-17")
assert len(STOCKS) == 60 and len(set(STOCKS + ETFS + LEV)) == 74


def fetch(t):
    f = f"{DIR}/{t}.json"
    if os.path.exists(f) and os.path.getsize(f) > 5000:
        return True
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=1230768000&period2=1797552000&interval=1d&events=div%2Csplit"
    for k in range(5):
        r = subprocess.run(["curl", "-s", "-o", f, "-w", "%{http_code}", "-H", "User-Agent: Mozilla/5.0", url], capture_output=True, text=True)
        if r.stdout.strip() == "200" and os.path.getsize(f) > 5000:
            return True
        time.sleep(2 * 2 ** k)
    print("FAILED", t, r.stdout)
    return False


def parse(t):
    j = json.load(open(f"{DIR}/{t}.json"))["chart"]["result"][0]
    idx = pd.to_datetime(j["timestamp"], unit="s").normalize()
    s = pd.Series(j["indicators"]["adjclose"][0]["adjclose"], index=idx, dtype=float).dropna()
    s = s[~s.index.duplicated(keep="last")]
    return s[s.index <= END]


def main():
    ok = []
    for t in STOCKS + ETFS + LEV:
        if fetch(t):
            ok.append(t)
        time.sleep(0.3)
    D0 = E.load()
    cal, tday = D0["dates"], D0["tday"]
    S = pd.DataFrame({t: parse(t) for t in ok})
    off = S.index.difference(cal[tday.values])
    print("yahoo bars on non-SPY-trading days:", len(off), list(off[:5]))
    S = S[S.index.isin(cal[tday.values])]
    Pn = S.reindex(cal).ffill()
    # compare with the original panel's SPY / GLD
    for t in ("SPY", "GLD"):
        a, b = Pn[t].pct_change(fill_method=None), D0["P"][t].pct_change(fill_method=None)
        print(t, "max |ret diff| vs original panel:", float((a - b).abs().max()))
    P = pd.concat([D0["P"][D0["crypto"]], Pn], axis=1)
    pd.to_pickle(dict(P=P, tday=tday, crypto=D0["crypto"], stocks=[t for t in STOCKS if t in ok], etfs=[t for t in ETFS if t in ok],
                      lev=[t for t in LEV if t in ok]), f"{DIR}/panel_stocks.pkl")
    info = pd.DataFrame({"first": S.apply(lambda s: s.first_valid_index()), "last": S.apply(lambda s: s.last_valid_index()),
                         "n": S.count(), "max_ret": S.pct_change(fill_method=None).max(), "min_ret": S.pct_change(fill_method=None).min(),
                         "gaps": S.apply(lambda s: s.loc[s.first_valid_index():].isna().sum())})
    pd.set_option("display.width", 200); pd.set_option("display.max_rows", 200)
    print(info.to_string())
    print("dropped:", [t for t in STOCKS + ETFS + LEV if t not in ok])


if __name__ == "__main__":
    main()
