"""Side check (not a review finding): large deviation between default and
high-iteration results at 24 dBm, 1000 REs, rho=0.5, fairness=2.
Is the reference or the default result wrong? Check the problem's
constraints (sum r_u p_u = P, r_u p_u >= rho P / U) and objective."""
import numpy as np
import torch

from common import banner, load_old

banner()
import sionna.sys.power_control as new_pc
from sionna.phy.utils import db_to_lin

old_pc = load_old("power_control")
PREC = "double"
num_ut, nre, pdbm, rho, f, ipn = 20, 1000, 24.0, 0.5, 2.0, 5e-10
P = 10 ** ((pdbm - 30) / 10)


def objective(tx, pl):
    q = 1 / (pl * ipn)
    p = tx / nre
    u = nre * torch.log1p(p * q)
    return (u ** (1 - f) / (1 - f)).sum().item(), u


for seed in (0, 1):
    g = np.random.default_rng(seed)
    pl = db_to_lin(torch.tensor(g.uniform(70, 110, size=num_ut)), precision=PREC)
    kw = dict(interference_plus_noise=ipn, num_allocated_re=nre, bs_max_power_dbm=pdbm,
              guaranteed_power_ratio=rho, fairness=f, precision=PREC)
    print(f"\nseed {seed}: P={P:.4g} W, guaranteed per user {rho*P/num_ut:.4g} W")
    for label, fn, extra in (
        ("new default", new_pc.downlink_fair_power_control, {}),
        ("old default", old_pc.downlink_fair_power_control, {}),
        ("new eps=0, 100 it", new_pc.downlink_fair_power_control,
         dict(eps_x=0.0, eps_y=0.0, max_n_iter=100)),
        ("new eps=0, 200 it", new_pc.downlink_fair_power_control,
         dict(eps_x=0.0, eps_y=0.0, max_n_iter=200)),
        ("new eps 1e-12, 100 it", new_pc.downlink_fair_power_control,
         dict(eps_x=1e-12, eps_y=1e-12, max_n_iter=100)),
    ):
        tx, ut = fn(pl, **kw, **extra)
        obj, _ = objective(tx, pl)
        print(f"  {label:>22}: sum tx/P = {tx.sum().item()/P:.6f}, "
              f"min tx/(rho P/U) = {(tx.min()/(rho*P/num_ut)).item():.6f}, "
              f"objective = {obj:.6e}, tx[:4] = {[f'{x:.4g}' for x in tx[:4].tolist()]}")
