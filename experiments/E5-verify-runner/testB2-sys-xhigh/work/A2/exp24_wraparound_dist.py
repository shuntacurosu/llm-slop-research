"""Finding 24: wraparound_dist documented as X-Y plane distance, computed in 3D.
Control: patched call taking the norm over [..., :2]."""
import math, inspect, textwrap
import torch
import sionna.sys.topology as topo
from sionna.sys import HexGrid, gen_hexgrid_topology
from sionna.phy import config
print("sionna.sys.topology from", topo.__file__)
config.seed = 5
grid = HexGrid(isd=500., cell_height=25., num_rings=1, device="cpu", precision="double")
d3 = math.sqrt(10**2 + 23.5**2)
print("expected 3D for 10 m horizontal, dz=23.5:", d3)
# min=max=d3 and UT height 1.5 -> r_min2=r_max2=100 -> UT exactly 10 m horizontally from own BS
ut, mirror, wd = grid(2, 4, d3, max_bs_ut_dist=d3, min_ut_height=1.5, max_ut_height=1.5)
own = torch.arange(grid.num_cells)
rel = ut[..., :2] - grid.cell_loc[None, :, None, None, :2]
print("horizontal dist UT->own BS: min/max", torch.linalg.vector_norm(rel, dim=-1).min().item(), torch.linalg.vector_norm(rel, dim=-1).max().item())
wd_own = wd[:, own, :, :, own] if False else torch.stack([wd[:, c, :, :, c] for c in range(grid.num_cells)], 1)
print("wraparound_dist to own cell: min/max", wd_own.min().item(), wd_own.max().item())
# general: compare wd with 2D and 3D norms of (ut - mirror_cell_per_ut_loc)
ut, mirror, wd = grid(50, 10, 35., min_ut_height=1.5, max_ut_height=22.5)
diff = ut[..., None, :] - mirror
n2, n3 = torch.linalg.vector_norm(diff[..., :2], dim=-1), torch.linalg.vector_norm(diff, dim=-1)
print("max|wd - 3D norm| =", (wd - n3).abs().max().item(), " max|wd - 2D norm| =", (wd - n2).abs().max().item())
# mirror selection: argmin over 2D == argmin over 3D?  (dz identical across mirror candidates)
ub = ut[..., None, None, :]
m = grid.mirror_cell_loc[None, None, None, None].to(ut.dtype)
D = ub - m
a2 = torch.linalg.vector_norm(D[..., :2], dim=-1).argmin(-1); a3 = torch.linalg.vector_norm(D, dim=-1).argmin(-1)
print("mirror_cell_loc shape", tuple(grid.mirror_cell_loc.shape), " argmin 2D==3D fraction:", (a2 == a3).double().mean().item())
# defaults (cell_height=0, UT height 0): 3D == 2D
g0 = HexGrid(isd=500., num_rings=1, device="cpu", precision="double")
u0, m0, w0 = g0(10, 5, 10.)
print("defaults (cell_height=0, ut height 0): max|wd - 2D| =", (w0 - torch.linalg.vector_norm((u0[..., None, :] - m0)[..., :2], dim=-1)).abs().max().item())
# control: patch to 2D norm
src = textwrap.dedent(inspect.getsource(HexGrid.call))
old = "ut_loc_bcast - mirror_loc_bcast.to(self.dtype),"
assert src.count(old) == 1
patched = src.replace(old, "(ut_loc_bcast - mirror_loc_bcast.to(self.dtype))[..., :2],  # PATCHED 2D", 1)
ns = dict(vars(topo)); exec(patched, ns)
orig = HexGrid.call; HexGrid.call = ns["call"]
try:
    config.seed = 5
    ut, mirror, wd = grid(2, 4, d3, max_bs_ut_dist=d3, min_ut_height=1.5, max_ut_height=1.5)
    wd_own = torch.stack([wd[:, c, :, :, c] for c in range(grid.num_cells)], 1)
    print("[patched 2D] wraparound_dist to own cell: min/max", wd_own.min().item(), wd_own.max().item())
finally:
    HexGrid.call = orig
# gen_hexgrid_topology discards wraparound_dist (no internal consumer)
print("gen_hexgrid_topology unpacks:", [l.strip() for l in inspect.getsource(gen_hexgrid_topology).splitlines() if "ut_loc, bs_virtual_loc, _ = grid(" in l])
