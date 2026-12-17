"""Side check (new issue): for which SNR range does downlink_fair_power_control
(fairness > 0, default tolerances) return a power allocation whose total
deviates from the BS budget P? Also checks whether the inner bisection stops
at its first midpoint (|kkt| < eps_y = 1e-4 everywhere).

Metric per draw: |sum_u tx_u / P - 1|. Reference (eps=0, 100 it.) has 0.
SNR per RE of user u: (P / sum r) / (pathloss_u * ipn).
"""
import sys

import numpy as np
import torch

from common import banner, load_old

banner()
import sionna.sys.power_control as new_pc
from sionna.phy.utils import db_to_lin

old_pc = load_old("power_control")
PREC = "double"
num_ut = 20
num_draws = 10
rows = []
print(f"num_ut={num_ut}, pathloss ~ U(70,110) dB, draws={num_draws} (seeds 0..{num_draws-1})")
print(f"{'P':>4} {'nRE':>5} {'rho':>4} {'f':>3} {'ipn':>8} | {'median SNR/RE [dB]':>18} | "
      f"{'new: median/max |sum/P-1|':>27} | {'old: median/max |sum/P-1|':>27}")
for pdbm, nre in ((24.0, 1000), (46.0, 1), (56.0, 1), (46.0, 100)):
    P = 10 ** ((pdbm - 30) / 10)
    for ipn in (1e-16, 1e-14, 1e-12, 1e-10, 5e-10):
        for rho in (0.0, 0.5):
            for f in (1.0, 2.0):
                dn, do, snr = [], [], []
                for seed in range(num_draws):
                    g = np.random.default_rng(seed)
                    pl_db = g.uniform(70, 110, size=num_ut)
                    pl = db_to_lin(torch.tensor(pl_db), precision=PREC)
                    kw = dict(interference_plus_noise=ipn, num_allocated_re=nre,
                              bs_max_power_dbm=pdbm, guaranteed_power_ratio=rho,
                              fairness=f, precision=PREC)
                    tn, _ = new_pc.downlink_fair_power_control(pl, **kw)
                    to, _ = old_pc.downlink_fair_power_control(pl, **kw)
                    dn.append(abs(tn.sum().item() / P - 1))
                    do.append(abs(to.sum().item() / P - 1))
                    snr.append(np.median(10 * np.log10(P / (num_ut * nre) / (10 ** (pl_db / 10) * ipn))))
                print(f"{pdbm:4.0f} {nre:5d} {rho:4.1f} {f:3.0f} {ipn:8.0e} | {np.median(snr):18.1f} | "
                      f"{np.median(dn):12.2e} / {max(dn):10.2e} | {np.median(do):12.2e} / {max(do):10.2e}",
                      flush=True)
