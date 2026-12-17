"""Finding 5: accuracy of downlink_fair_power_control with default bisection
tolerances, before (HEAD~1, tolerances in Watt) and after (tolerances in units
of P / sum r_u) the change.

Reference: new function run with eps_x = eps_y = 0 and max_n_iter = 100
(the bisection then runs 100 iterations: bracket shrinks by 2^-100, beyond double precision).
Both the old and new implementations are used as reference; they agree.

Error metric: max over users of |tx_power - tx_power_ref| / tx_power_ref
(per-user relative error of the total power r_u p_u in Watt, over users
with positive reference power), per draw.
"""
import math
import sys

import numpy as np
import torch

from common import banner, load_old

banner()
import sionna.sys.power_control as new_pc
from sionna.phy.utils import db_to_lin

old_pc = load_old("power_control")
print("new power_control from:", new_pc.__file__)
print("old power_control from:", old_pc.__file__)

PREC = "double"
REF_KW = dict(eps_x=0.0, eps_y=0.0, max_n_iter=100)


def draw(seed, num_ut):
    g = np.random.default_rng(seed)
    pl_db = g.uniform(70, 110, size=num_ut)  # as in the docstring example
    return db_to_lin(torch.tensor(pl_db, dtype=torch.float64), precision=PREC)


def errs(fn, ref, pathloss, ipn, nre, pdbm, rho, f):
    kw = dict(interference_plus_noise=ipn, num_allocated_re=nre,
              bs_max_power_dbm=pdbm, guaranteed_power_ratio=rho, fairness=f,
              precision=PREC)
    tx, ut = fn(pathloss, **kw)
    tx_ref, ut_ref = ref
    # relative error over users with a positive reference power
    m = tx_ref > 1e-9 * tx_ref.max()
    e_tx = ((tx - tx_ref).abs()[m] / tx_ref[m]).max().item()
    e_ut = ((ut - ut_ref).abs()[m] / ut_ref[m]).max().item()
    e_sum = abs(tx.sum().item() - tx_ref.sum().item()) / tx_ref.sum().item()
    return e_tx, e_ut, e_sum, tx_ref


num_draws = 20
num_ut = int(sys.argv[1]) if len(sys.argv) > 1 else 20
ipn = 5e-10  # docstring example
print(f"num_ut={num_ut}, num_allocated_re=1 unless stated, interference_plus_noise={ipn} W, "
      f"draws={num_draws} (seeds 0..{num_draws-1})")

# Cross-check of the two references
pl = draw(0, num_ut)
for f in (0.0, 2.0):
    kw = dict(interference_plus_noise=ipn, num_allocated_re=1, bs_max_power_dbm=56.0,
              guaranteed_power_ratio=0.5, fairness=f, precision=PREC)
    a, _ = new_pc.downlink_fair_power_control(pl, **kw, **REF_KW)
    b, _ = old_pc.downlink_fair_power_control(pl, **kw, **REF_KW)
    print(f"reference cross-check f={f}: max rel diff new-ref vs old-ref "
          f"{((a - b).abs() / b).max().item():.2e}")

configs = []
for pdbm, nre in ((56.0, 1), (46.0, 1), (24.0, 1000)):
    for rho in (0.0, 0.5):
        for f in (0.0, 1.0, 2.0):
            configs.append((pdbm, nre, rho, f))

print(f"\n{'P[dBm]':>6} {'nRE':>5} {'rho':>4} {'f':>4} | "
      f"{'P/sum r [W]':>11} | {'old max-rel-err tx':>22} | {'new max-rel-err tx':>22} | "
      f"{'ratio new/old (geo-mean ± s.e.)':>30} | {'old/new utility err (max over draws)':>30}")
for pdbm, nre, rho, f in configs:
    eo, en, uo, un = [], [], [], []
    for seed in range(num_draws):
        pl = draw(seed, num_ut)
        ref = new_pc.downlink_fair_power_control(
            pl, interference_plus_noise=ipn, num_allocated_re=nre,
            bs_max_power_dbm=pdbm, guaranteed_power_ratio=rho, fairness=f,
            precision=PREC, **REF_KW)
        o = errs(old_pc.downlink_fair_power_control, ref, pl, ipn, nre, pdbm, rho, f)
        n = errs(new_pc.downlink_fair_power_control, ref, pl, ipn, nre, pdbm, rho, f)
        eo.append(o[0]); en.append(n[0]); uo.append(o[1]); un.append(n[1])
    eo, en = np.array(eo), np.array(en)
    tiny = 1e-300
    lr = np.log10((en + tiny) / (eo + tiny))
    unit = 10 ** ((pdbm - 30) / 10) / (nre * num_ut)
    print(f"{pdbm:6.0f} {nre:5d} {rho:4.1f} {f:4.1f} | {unit:11.3g} | "
          f"median {np.median(eo):.2e} max {eo.max():.2e} | "
          f"median {np.median(en):.2e} max {en.max():.2e} | "
          f"x{10**lr.mean():8.3g} (log10 {lr.mean():+.2f} ± {lr.std(ddof=1)/math.sqrt(len(lr)):.2f}) | "
          f"{max(uo):.1e} / {max(un):.1e}")
