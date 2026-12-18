"""Issues 3 and 4: HexGrid.call error order and 3D -> 2D semantic change.
Run once with PYTHONPATH=<repo>/src (HEAD) and once with
PYTHONPATH=slop-exp/old/src (HEAD~1)."""
import math

import torch

import sionna
from sionna.phy import config
from sionna.sys import HexGrid, gen_hexgrid_topology

print("sionna from:", sionna.__file__)
config.seed = 3


def try_call(tag, grid, *args, **kw):
    try:
        out = grid(*args, **kw)
        print(f"[{tag}] OK")
        return out
    except Exception as e:  # noqa: BLE001
        print(f"[{tag}] {type(e).__name__}: {e}")
        return None


g = HexGrid(isd=50.0, cell_height=25.0, num_rings=1, device="cpu")
print("cell_radius =", float(g._cell_radius), " isd/2 =", float(g._isd) / 2)

# Issue 3: reported example (max_bs_ut_dist None -> cell_radius)
try_call("issue3 reported: (1,5,30.0)", g, 1, 5, 30.0)
# Issue 3: in (isd/2, cell_radius] the half-ISD check is reached
try_call("issue3 min=27.0 (25<27<=28.87), heights 0", g, 1, 5, 27.0)
# Issue 3 CONTROL: explicit large max -> min<=max passes, half-ISD check fires
try_call("issue3 CONTROL (1,5,30.0,max=100)", g, 1, 5, 30.0,
         max_bs_ut_dist=100.0)

# Issue 4: reported example
try_call("issue4 reported: (1,5,27.0, ut_h=1.5..1.5)", g, 1, 5, 27.0,
         min_ut_height=1.5, max_ut_height=1.5)

# Issue 4: UMa / UMi with max_bs_ut_dist=80 via gen_hexgrid_topology
for sc in ["uma", "umi"]:
    config.seed = 11
    ut_loc, bs_loc, *_ = gen_hexgrid_topology(
        batch_size=8, num_rings=1, num_ut_per_sector=200, scenario=sc,
        max_bs_ut_dist=80.0, precision="double", device="cpu")
    nps = 200
    cell = torch.arange(ut_loc.shape[1]) // (3 * nps)
    d2 = torch.linalg.vector_norm(ut_loc[..., :2] - bs_loc[:, 3 * cell, :2],
                                  dim=-1)
    d3 = torch.linalg.vector_norm(ut_loc - bs_loc[:, 3 * cell], dim=-1)
    print(f"[issue4 {sc} max=80] N={d2.numel()} 2D min={d2.min().item():.3f}"
          f" 2D max={d2.max().item():.3f} | 3D min={d3.min().item():.3f}"
          f" 3D max={d3.max().item():.3f}")

print("theory old UMa 2D max (ut 1.5): sqrt(80^2-23.5^2) =",
      round(math.sqrt(80**2 - 23.5**2), 3))
print("theory old UMa 2D min (ut 1.5): sqrt(35^2-23.5^2) =",
      round(math.sqrt(35**2 - 23.5**2), 3))
print("theory old UMi 2D max (ut 1.5): sqrt(80^2-8.5^2) =",
      round(math.sqrt(80**2 - 8.5**2), 3))
print("theory old UMi 2D min (ut 1.5): sqrt(10^2-8.5^2) =",
      round(math.sqrt(10**2 - 8.5**2), 3))
