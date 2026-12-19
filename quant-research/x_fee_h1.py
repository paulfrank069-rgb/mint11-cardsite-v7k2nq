"""Step 1: re-run the 1h families H1MOM / H1REV / H1SEAS (identical grid and builders, imported from x_h1) at 0, 1, 2, 5 bp fee."""
import numpy as np
import engine, x_h1
from x_fee_lib import FEES, run_family_set

if __name__ == "__main__":
    D = x_h1.load_h1()
    S = x_h1.specs()
    masks = {"BAR": engine.rebal_mask(D["dates"], "BAR"), "D": engine.rebal_mask(D["dates"], "D4H")}
    sched = {"BAR": "sampled every 1h bar, filled at next 1h close",
             "D": "sampled once a day at the close of the 20:00 UTC bar, filled at next 1h close"}
    run_family_set(D, S, x_h1.build, list(FEES), x_h1.LEVS, x_h1.REBALS, 24, 30, 1.0, masks, sched)
