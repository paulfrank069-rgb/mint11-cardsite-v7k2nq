"""Walk-forward evaluation + diagnostics for the alts extension."""
import numpy as np, pandas as pd
import engine as E, wf
import x_alts as A
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 50); pd.set_option("display.max_colwidth", 200)
g, ceil = wf.run_spaces(["ALTMOM", "ALTLS", "ALTTREND"], out_csv="results_alts.csv", pooled="ALT_ALL")
g.to_csv("results_alts_summary.csv", index=False); ceil.to_csv("results_alts_ceiling.csv", index=False)
print("rules", len(g), "usable_all3", int(g.usable_all3.sum()))
print(g.head(12).round(3).to_string(index=False))
print("USABLE:"); print(g[g.usable_all3].round(3).to_string(index=False))
print(ceil.drop(columns=["desc_dd50"]).round(3).to_string(index=False))
print(ceil[["family", "desc_dd50"]].to_string(index=False))
