"""Round 2 extension `ml`: machine-learning asset/direction selector (family MLSEL).

Pipeline (everything a function of the price frame P only, so engine.check_no_lookahead covers features + fitting + prediction):
  features(P)  -> per (asset, day t) features from closes <= t, standardised with EXPANDING pooled statistics
  targets(P,h) -> forward h-day return from close t+1 to close t+1+h (raw, or / (vol30[t]*sqrt(h)))
  predict(P, spec) -> models re-fit every 1 Mar / 1 Sep from 2019-03-01 on rows whose target window ended before the fit date
                      (row s is used at fit index f only if s+1+h <= f-1); day t is predicted by the latest model with f <= t.
  rule(pred, name) -> signed weights.
The grid (SPECS x RULES x REBALS x LEVS) is fixed here, before any result was looked at.
"""
import sys, os, time, warnings
import numpy as np, pandas as pd
import engine as E

warnings.filterwarnings("ignore")
RET_L = [1, 3, 5, 10, 20, 60, 120]
VOL_L = [10, 30, 90]
SMA_L = [20, 50, 200]
RANK_L = [5, 20, 60]
HORIZONS = [1, 5, 10]
MODELS = ["ridge1", "ridge100", "gb_shallow", "gb_deep", "gbclf"]
WINDOWS = ["exp", "roll2y"]
RULES = ["abs1", "abs2", "abs3", "long_top1", "long_top2", "long_top3", "ls"]
REBALS = ["D", "W0", "W3"]
LEVS = [("fix", 1, 1), ("fix", 2, 2), ("fix", 3, 3), ("vt", 0.4, 3), ("vt", 0.8, 3), ("vt", 1.2, 3)]
FIRST_FIT = "2019-03-01"
MIN_ROWS = 500
SPECS = [(m, h, sc, w) for m in MODELS for h in HORIZONS for sc in (["sign"] if m == "gbclf" else ["raw", "volscaled"]) for w in WINDOWS]
NOSTD = ("xrank", "is_")
PRED_DIR = os.path.join(E.DATA, "ml")
os.makedirs(PRED_DIR, exist_ok=True)


def spec_name(s):
    return f"{s[0]}_h{s[1]}_{s[2]}_{s[3]}"


def features(P):
    """dict name -> DataFrame (T x N). Only closes <= t are used for row t."""
    R = P.pct_change(fill_method=None)
    F = {}
    for L in RET_L:
        F[f"ret{L}"] = P / P.shift(L) - 1
    for L in VOL_L:
        F[f"vol{L}"] = R.rolling(L).std()
    for L in SMA_L:
        F[f"dsma{L}"] = P / P.rolling(L).mean() - 1
    up = R.clip(lower=0).rolling(14).mean(); dn = (-R.clip(upper=0)).rolling(14).mean()
    F["rsi14"] = (up / (up + dn)).where((up + dn) > 0, 0.5).where(R.rolling(14).count() == 14)
    # worst peak-to-trough inside the trailing 20-day window
    dd = pd.DataFrame(0.0, index=P.index, columns=P.columns)
    V = P.values
    out = np.full(V.shape, np.nan)
    for t in range(19, len(V)):
        w = V[t - 19:t + 1]
        out[t] = (w / np.maximum.accumulate(w, axis=0) - 1).min(axis=0)
    F["mdd20"] = pd.DataFrame(out, index=P.index, columns=P.columns)
    for L in RANK_L:
        F[f"xrank{L}"] = F[f"ret{L}"].rank(axis=1, pct=True) - 0.5
    one = pd.DataFrame(1.0, index=P.index, columns=P.columns)
    F["btc_ret20"] = one.mul(F["ret20"]["BTC"], axis=0)
    F["btc_ret60"] = one.mul(F["ret60"]["BTC"], axis=0)
    F["btc_vol30"] = one.mul(F["vol30"]["BTC"], axis=0)
    F["spy_ret20"] = one.mul(F["ret20"]["SPY"], axis=0)
    F["is_stock"] = one * 0 + np.array([float(c == "SPY") for c in P.columns])
    F["is_gold"] = one * 0 + np.array([float(c == "GLD") for c in P.columns])
    # valid row: price and every feature present
    ok = P.notna().values.copy()
    for k, v in F.items():
        ok &= v.notna().values
    # expanding standardisation: mean/std over all valid (asset, day<=t) rows, per feature
    cnt = np.cumsum(ok.sum(1))
    Z = {}
    for k, v in F.items():
        x = np.where(ok, v.values, 0.0)
        if k.startswith(NOSTD):
            Z[k] = np.where(ok, x, np.nan); continue
        s1 = np.cumsum(x.sum(1)); s2 = np.cumsum((x * x).sum(1))
        with np.errstate(all="ignore"):
            mu = s1 / cnt
            sd = np.sqrt(np.maximum(s2 / cnt - mu * mu, 0))
            z = (x - mu[:, None]) / sd[:, None]
        z = np.where(ok & (cnt[:, None] >= 100) & (sd[:, None] > 0), np.clip(z, -5, 5), np.nan)
        Z[k] = z
    names = list(Z)
    X = np.stack([Z[k] for k in names], axis=2)  # T x N x K
    ok &= ~np.isnan(X).any(axis=2)
    return X, ok, names, F["vol30"].values


def targets(P, h, vol30):
    V = P.values
    T = len(V)
    y = np.full(V.shape, np.nan)
    if T > h + 1:
        y[:T - h - 1] = V[h + 1:] / V[1:T - h] - 1
    return y, y / (vol30 * np.sqrt(h))


def make_model(m):
    if m.startswith("ridge"):
        from sklearn.linear_model import Ridge
        return Ridge(alpha=float(m[5:]), solver="cholesky")
    import lightgbm as lgb
    kw = dict(learning_rate=0.03, subsample=1.0, colsample_bytree=1.0, min_child_samples=50, reg_lambda=1.0,
              random_state=0, n_jobs=1, deterministic=True, force_col_wise=True, verbose=-1)
    if m == "gb_shallow":
        return lgb.LGBMRegressor(n_estimators=200, max_depth=3, num_leaves=8, **kw)
    if m == "gb_deep":
        return lgb.LGBMRegressor(n_estimators=400, max_depth=5, num_leaves=32, **kw)
    if m == "gbclf":
        return lgb.LGBMClassifier(n_estimators=200, max_depth=3, num_leaves=8, **kw)
    raise ValueError(m)


def fit_dates(dates):
    out, ts = [], pd.Timestamp(FIRST_FIT)
    while ts <= dates[-1]:
        out.append(ts)
        ts = ts + pd.DateOffset(months=6)
    return out


def predict(P, spec, feat=None, want_imp=False):
    """T x N matrix of out-of-sample predictions (NaN where none). Uses nothing but P."""
    m, h, sc, win = spec
    X, ok, names, vol30 = feat if feat is not None else features(P)
    yraw, yvs = targets(P, h, vol30)
    y = yvs if sc == "volscaled" else yraw
    dates = P.index
    T, N, K = X.shape
    pred = np.full((T, N), np.nan)
    fds = fit_dates(dates)
    imps = []
    for i, fd in enumerate(fds):
        f = dates.searchsorted(fd)
        f_next = dates.searchsorted(fds[i + 1]) if i + 1 < len(fds) else T
        last = f - 2 - h                      # last usable row: s + 1 + h <= f - 1
        first = dates.searchsorted(fd - pd.DateOffset(years=2)) if win == "roll2y" else 0
        if last < first:
            continue
        tr = ok[first:last + 1] & np.isfinite(y[first:last + 1])
        if sc == "sign":
            tr &= yraw[first:last + 1] != 0   # drop exact zeros (SPY/GLD closed days)
        Xtr = X[first:last + 1][tr]; ytr = y[first:last + 1][tr]
        if len(ytr) < MIN_ROWS:
            continue
        mdl = make_model(m)
        if sc == "sign":
            mdl.fit(Xtr, (ytr > 0).astype(int))
        else:
            mdl.fit(Xtr, ytr)
        te = ok[f:f_next]
        if te.any():
            Xte = X[f:f_next][te]
            p = mdl.predict_proba(Xte)[:, 1] - 0.5 if sc == "sign" else mdl.predict(Xte)
            blk = pred[f:f_next]
            blk[te] = p
        if want_imp:
            if m.startswith("ridge"):
                imps.append(mdl.coef_.copy())
            else:
                imps.append(mdl.booster_.feature_importance(importance_type="gain").astype(float))
    if want_imp:
        return pred, names, np.array(imps)
    return pred


def rule(pred, name):
    """Signed weights (T x N), sum |w| <= 1, from the prediction row of the same day."""
    T, N = pred.shape
    B = np.zeros((T, N))
    p = np.where(np.isnan(pred), 0.0, pred)
    valid = ~np.isnan(pred)
    for t in np.nonzero(valid.any(1))[0]:
        pv = p[t]; v = valid[t]
        if name.startswith("abs"):
            K = int(name[3:])
            o = np.argsort(-np.where(v, np.abs(pv), -1.0), kind="stable")[:K]
            for j in o:
                if v[j] and pv[j] != 0:
                    B[t, j] = np.sign(pv[j]) / K
        elif name.startswith("long_top"):
            K = int(name[8:])
            o = np.argsort(-np.where(v, pv, -np.inf), kind="stable")[:K]
            for j in o:
                if v[j] and pv[j] > 0:
                    B[t, j] = 1.0 / K
        elif name == "ls":
            if v.sum() >= 4:
                hi = np.argsort(-np.where(v, pv, -np.inf), kind="stable")[:2]
                lo = np.argsort(np.where(v, pv, np.inf), kind="stable")[:2]
                B[t, hi] += 0.25; B[t, lo] -= 0.25
    return B


def build(P, spec, rname):
    return rule(predict(P, spec), rname)


def _work(spec):
    D = E.load()
    t0 = time.time()
    pred, names, imps = predict(D["P"], spec, want_imp=True)
    np.save(f"{PRED_DIR}/pred_{spec_name(spec)}.npy", pred)
    np.save(f"{PRED_DIR}/imp_{spec_name(spec)}.npy", imps)
    return spec_name(spec), time.time() - t0


def stage_predict(nproc=3):
    from multiprocessing import Pool
    D = E.load()
    _, _, names, _ = features(D["P"])
    pd.Series(names).to_csv(f"{PRED_DIR}/feature_names.csv", index=False)
    with Pool(nproc) as pool:
        for nm, dt in pool.imap_unordered(_work, SPECS):
            print(f"{nm} {dt:.0f}s", flush=True)


def stage_lookahead():
    """Full-pipeline look-ahead test: refit everything from scratch on truncated prices."""
    D = E.load()
    P = D["P"]
    cut = int(len(P) * 0.85)
    test = [("ridge1", 5, "volscaled", "exp"), ("ridge100", 1, "raw", "roll2y"), ("gb_shallow", 1, "raw", "exp"),
            ("gb_shallow", 10, "volscaled", "roll2y"), ("gb_deep", 5, "raw", "exp"), ("gb_deep", 1, "volscaled", "roll2y"),
            ("gbclf", 1, "sign", "exp"), ("gbclf", 10, "sign", "roll2y")]
    for spec in test:
        cache = {}

        def pr(Pd):
            if len(Pd) not in cache:
                cache[len(Pd)] = predict(Pd, spec)   # recomputed for the truncated frame (different length)
            return cache[len(Pd)]
        for rn in RULES:
            assert E.check_no_lookahead(lambda Pd: rule(pr(Pd), rn), D)
        a, b = cache[len(P)][:cut], cache[cut]
        same_nan = (np.isnan(a) == np.isnan(b)).all()
        dmax = np.nanmax(np.abs(a - b))
        saved = np.load(f"{PRED_DIR}/pred_{spec_name(spec)}.npy")
        d2 = np.nanmax(np.abs(saved - cache[len(P)]))
        print(f"look-ahead OK {spec_name(spec)}: 7 rules pass; raw prediction max|diff| on truncated refit = {dmax:.2e}, "
              f"same NaN pattern {same_nan}; n preds {np.isfinite(b).sum()}; saved-vs-recomputed {d2:.1e}", flush=True)
        assert same_nan and dmax < 1e-9


def stage_family():
    D = E.load()
    chunks, rows = [], []
    for spec in SPECS:
        pred = np.load(f"{PRED_DIR}/pred_{spec_name(spec)}.npy")
        for rn in RULES:
            B = rule(pred, rn)
            r, meta = E.run_grid(D, B, levs=LEVS, rebals=REBALS)
            chunks.append(r)
            for mt in meta:
                rows.append(dict(model=spec[0], h=spec[1], target=spec[2], window=spec[3], rule=rn, **mt,
                                 desc=f"MLSEL {spec[0]} target=fwd{spec[1]}d {spec[2]} window={spec[3]} refit 1Mar/1Sep | rule {rn} | "
                                      f"rebal {mt['rebal']} | {mt['lev']}"))
    rets = np.concatenate(chunks)
    E.save_family("MLSEL", rets, pd.DataFrame(rows))


def stage_wf():
    import wf
    g, ceil = wf.run_spaces(["MLSEL"], out_csv="results_ml.csv")
    g.to_csv("results_ml_summary.csv", index=False); ceil.to_csv("results_ml_ceiling.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
    print(g.round(3).to_string(index=False))
    print(ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
    print(ceil.desc_dd50.tolist())
    print("usable:", int(g.usable_all3.sum()), "of", len(g))


if __name__ == "__main__":
    print("specs", len(SPECS), "base signals", len(SPECS) * len(RULES), "configs", len(SPECS) * len(RULES) * len(REBALS) * len(LEVS))
    for st in sys.argv[1:]:
        globals()["stage_" + st]()
