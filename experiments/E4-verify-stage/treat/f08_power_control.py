"""Finding 8: downlink_fair_power_control total power vs bs_max_power (absolute eps_x)."""
import math, torch
import sionna.sys.power_control as pc
from sionna.sys import downlink_fair_power_control
from sionna.phy import config

print("power_control from:", pc.__file__, "| precision:", config.precision)
torch.manual_seed(0)
B, U = 2000, 10
pl_db = 80 + 20 * torch.rand(B, U)          # 80..100 dB
pl = 10 ** (pl_db / 10)
noise = 1e-15                                 # W per RE -> 1/cq in 1e-7..1e-5 W/RE


def run(dbm, nre, gpr, fair, **kw):
    tx, util = downlink_fair_power_control(pl, noise, nre, bs_max_power_dbm=dbm,
                                           guaranteed_power_ratio=gpr, fairness=fair, precision="double", **kw)
    pmax = 10 ** ((dbm - 30) / 10)
    ratio = tx.sum(-1).double() / pmax
    return ratio


def show(label, r):
    print(f"{label}: sum(tx_power)/P_max  min {r.min():.4f}  max {r.max():.4f}  "
          f"mean|err| {(r-1).abs().mean()*100:.2f}%  frac>1.01: {(r>1.01).double().mean()*100:.1f}%  "
          f"worst over-power {10*math.log10(r.max()):.2f} dB")


nre = torch.full((B, U), 1000)
print("Claim case: 24 dBm, 10 UT x 1000 RE, fairness=0, guaranteed_power_ratio=0")
show("  current (eps_x=1e-5 default)", run(24.0, nre, 0.0, 0.0))
show("  control eps_x=eps_y=1e-12   ", run(24.0, nre, 0.0, 0.0, eps_x=1e-12, eps_y=1e-12))
print("Theory bound: |d mu_inv| <= 1000/2^27 =", 1000 / 2**27, "-> |dP| <= 1e4 *", 1000 / 2**27, "=",
      1e4 * 1000 / 2**27, "W =", 100 * 1e4 * 1000 / 2**27 / 10 ** (-0.6), "% of 0.251 W")
print("Other settings (current defaults):")
show("  24 dBm, default gpr=0.5, fairness=0", run(24.0, nre, 0.5, 0.0))
show("  24 dBm, gpr=0, fairness=1          ", run(24.0, nre, 0.0, 1.0))
show("  24 dBm, gpr=0, fairness=1, control ", run(24.0, nre, 0.0, 1.0, eps_x=1e-12, eps_y=1e-12))
show("  24 dBm, 10 UT x 100 RE, gpr=0, f=0  ", run(24.0, torch.full((B, U), 100), 0.0, 0.0))
show("  46 dBm, 10 UT x 1000 RE, gpr=0, f=0 ", run(46.0, nre, 0.0, 0.0))
show("  56 dBm, 10 UT x 1000 RE, gpr=0, f=0 ", run(56.0, nre, 0.0, 0.0))
show("  56 dBm, default gpr/fairness        ", run(56.0, nre, 0.5, 0.0))
