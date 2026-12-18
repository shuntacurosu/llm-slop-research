"""Issue 1 (side observation): for isd/2 < min_bs_ut_dist <= ~52.5 (isd=100)
UTs stay inside the hexagon, but is the drop still uniform by area?
Compare the empirical CDF of |alpha| (angle from the edge normal) with the
exact CDF of the valid region {r >= r_min} inside the half sector."""
import math

import torch

import sionna
from sionna.phy import config
from sionna.phy.channel import drop_uts_in_sector

print("sionna from:", sionna.__file__)
config.seed = 7
A = 50.0  # apothem, isd = 100


def true_cdf(alpha, rmin):
    # Twice the area between angle 0 and alpha of {r_min <= r <= A/cos}
    a_s = math.acos(min(1.0, A / rmin)) if rmin > A else 0.0
    def F(x):
        x = max(x, a_s)
        return A * A * (math.tan(x) - math.tan(a_s)) - rmin**2 * (x - a_s)
    return F(alpha) / F(math.pi / 6)


for rmin in [35.0, 50.0, 51.0, 52.0]:
    xy = drop_uts_in_sector(50, 4000, rmin, 100.0, precision="double",
                            device="cpu")
    ang = torch.rad2deg(torch.atan2(xy[..., 1], xy[..., 0])) % 60.0
    a = torch.deg2rad(torch.abs(ang - 30.0)).flatten()
    n = a.numel()
    # KS statistic against the exact CDF on a grid of points
    worst = 0.0
    for q in torch.linspace(0.0, math.pi / 6, 301).tolist():
        emp = (a <= q).double().mean().item()
        worst = max(worst, abs(emp - true_cdf(q, rmin)))
    # 99% KS critical value ~ 1.63 / sqrt(n)
    print(f"min={rmin}: N={n}, KS D={worst:.4f}, 99% crit={1.63/math.sqrt(n):.4f}"
          f", frac |alpha|<10deg emp={(a < math.radians(10)).double().mean().item():.4f}"
          f" true={true_cdf(math.radians(10), rmin):.4f}")
