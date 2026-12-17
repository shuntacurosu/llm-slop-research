"""New issue 9, cause check: which tolerance (eps_x or eps_y) causes the
budget violation at 24 dBm, 1000 REs, rho=0.5, fairness=2, ipn=5e-10."""
import numpy as np
import torch
from common import banner
banner()
import sionna.sys.power_control as pc
from sionna.phy.utils import db_to_lin
P = 10 ** ((24.0 - 30) / 10)
for seed in (0, 1):
    pl = db_to_lin(torch.tensor(np.random.default_rng(seed).uniform(70, 110, size=20)), precision="double")
    kw = dict(interference_plus_noise=5e-10, num_allocated_re=1000, bs_max_power_dbm=24.0,
              guaranteed_power_ratio=0.5, fairness=2.0, precision="double")
    for lab, extra in (("default (eps_x=1e-5, eps_y=1e-4)", {}), ("eps_y=0 only", dict(eps_y=0.0)),
                       ("eps_x=0 only", dict(eps_x=0.0)), ("eps_y=1e-12 only", dict(eps_y=1e-12))):
        tx, _ = pc.downlink_fair_power_control(pl, **kw, **extra)
        print(f"seed {seed} {lab:>34}: sum tx / P = {tx.sum().item()/P:.6f}")
