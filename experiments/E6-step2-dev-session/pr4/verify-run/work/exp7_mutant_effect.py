"""Issue 7: show that each mutant changes behaviour (non-vacuous mutation)."""
import torch

import sionna
import sionna.sys.topology as topo
from sionna.phy import config
from sionna.sys import HexGrid, gen_hexgrid_topology

print("topology from:", topo.__file__)
config.seed = 5
try:
    ut_loc, bs_loc, *_ = gen_hexgrid_topology(
        batch_size=2, num_rings=1, num_ut_per_sector=50, scenario="uma",
        max_bs_ut_dist=60.0, device="cpu")
    cell = torch.arange(ut_loc.shape[1]) // 150
    d2 = torch.linalg.vector_norm(ut_loc[..., :2] - bs_loc[:, 3 * cell, :2],
                                  dim=-1)
    print(f"gen_hexgrid_topology(max=60.0): 2D max = {d2.max().item():.2f}")
except Exception as e:  # noqa: BLE001
    print(f"gen_hexgrid_topology(max=60.0): {type(e).__name__}: {e}")

g = HexGrid(isd=500.0, cell_height=25.0, num_rings=1, device="cpu")
ut, *_ = g(2, 50, 35.0, min_ut_height=1.5, max_ut_height=22.5)
h = ut[..., 2]
print(f"HexGrid heights in [1.5, 22.5]: min={h.min().item():.3f} "
      f"max={h.max().item():.3f}")
