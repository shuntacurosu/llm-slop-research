"""Findings 8, 12, 18: convert_hex_coord truncation, HexGrid r_max2 checks, show mirrors."""
import math
import numpy as np
import torch
import matplotlib
matplotlib.use("Agg")
import sionna.sys.topology as topo
from sionna.phy import config
from sionna.sys import HexGrid, convert_hex_coord
from sionna.sys.topology import Hexagon

config.device = "cpu"
print("topology module:", topo.__file__, "precision:", config.precision)

# ---------------- Finding 8 ----------------
print("\n--- Finding 8 ---")
e = convert_hex_coord(torch.tensor([1, 1]), "offset2euclid", hex_radius=1.0)
b = convert_hex_coord(e, "euclid2offset", hex_radius=1.0)
print("offset (1,1) -> euclid", e.tolist(), "-> offset", b.tolist())
for radius in (1.0, 0.1, 288.675):
    offs = torch.tensor([[c, r] for c in range(-6, 7) for r in range(-6, 7)])
    eu = convert_hex_coord(offs, "offset2euclid", hex_radius=radius)
    back = convert_hex_coord(eu, "euclid2offset", hex_radius=radius)
    bad = (back != offs).any(-1)
    print(f"radius {radius}: round-trip failures {bad.sum().item()}/{len(offs)}; examples:",
          [(o.tolist(), bk.tolist()) for o, bk in zip(offs[bad][:4], back[bad][:4])])
# float64 precision
eu64 = convert_hex_coord(offs, "offset2euclid", hex_radius=1.0, precision="double")
back64 = convert_hex_coord(eu64, "euclid2offset", hex_radius=1.0, precision="double")
print("radius 1.0 double: failures", (back64 != offs).any(-1).sum().item())
# off-centre snapping
pts = torch.tensor([[2.9, 0.0], [-1.4, 0.0], [0.0, -0.5], [0.0, 1.5]])
print("off-centre points", pts.tolist(), "-> offset", convert_hex_coord(pts, "euclid2offset", hex_radius=1.0).tolist())
# public classes
h = Hexagon(radius=1.0, coord=e.tolist(), coord_type="euclid")
print("Hexagon(coord_type='euclid', centre of offset (1,1)).coord_offset =", h.coord_offset.tolist(), "coord_euclid =", h.coord_euclid.tolist())
g_eu = HexGrid(num_rings=1, cell_radius=1.0, center_loc=e.tolist(), center_loc_type="euclid")
g_of = HexGrid(num_rings=1, cell_radius=1.0, center_loc=(1, 1), center_loc_type="offset")
print("HexGrid(center euclid of (1,1)).cell_loc[0] =", g_eu.cell_loc[0].tolist(),
      " vs HexGrid(center offset (1,1)).cell_loc[0] =", g_of.cell_loc[0].tolist())
# control: round-based conversion
orig = topo.convert_hex_coord


def patched(coord, conversion_type, hex_radius=None, precision=None, device=None):
    if conversion_type == "euclid2offset":
        coord = coord.to(torch.float32 if precision in (None, "single") else torch.float64)
        hr = torch.as_tensor(hex_radius, dtype=coord.dtype)
        col = torch.round(coord[..., 0] / (1.5 * hr)).to(torch.int32)
        row = torch.round((coord[..., 1] - (col % 2).to(coord.dtype) * math.sqrt(3) * hr / 2) / (math.sqrt(3) * hr)).to(torch.int32)
        return torch.stack([col, row], -1)
    return orig(coord, conversion_type, hex_radius=hex_radius, precision=precision, device=device)


topo.convert_hex_coord = patched
try:
    back = topo.convert_hex_coord(eu, "euclid2offset", hex_radius=radius)
    eu1 = topo.convert_hex_coord(offs, "offset2euclid", hex_radius=1.0)
    back1 = topo.convert_hex_coord(eu1, "euclid2offset", hex_radius=1.0)
    print("[control round] radius 1.0 failures:", (back1 != offs).any(-1).sum().item())
    h = Hexagon(radius=1.0, coord=e.tolist(), coord_type="euclid")
    print("[control] Hexagon(euclid).coord_offset =", h.coord_offset.tolist())
finally:
    topo.convert_hex_coord = orig

# ---------------- Finding 12 ----------------
print("\n--- Finding 12 ---")
config.seed = 4
grid = HexGrid(num_rings=1, isd=500.0, cell_height=25.0)
ut, _, _ = grid(50, 20, 35.0, max_bs_ut_dist=40.0, min_ut_height=1.5, max_ut_height=22.5)
d3 = torch.linalg.norm(ut - grid.cell_loc[None, :, None, None, :], dim=-1)
print(f"min=35,max=40: 3D BS-UT dist range [{d3.min():.2f}, {d3.max():.2f}] m; "
      f"<35: {(d3 < 35).float().mean()*100:.1f}%  >40: {(d3 > 40).float().mean()*100:.1f}%")
z = ut[..., 2]
print("   r_min2 =", 35**2 - 2.5**2, "r_max2 =", 40**2 - 23.5**2)
try:
    ut2, _, _ = grid(5, 4, 10.0, max_bs_ut_dist=20.0, min_ut_height=1.5, max_ut_height=22.5)
    print("min=10,max=20: NaN UT locations:", torch.isnan(ut2).any(-1).float().mean().item() * 100, "%")
except Exception as ex:
    print("min=10,max=20 raised:", type(ex).__name__, ex)
try:
    ut3, _, _ = grid(5, 4, 35.0, max_bs_ut_dist=20.0, min_ut_height=1.5, max_ut_height=22.5)
except Exception as ex:
    print("min=35,max=20 raised:", type(ex).__name__, ex)
# feasibility of the 35..40 m request for each UT height
for zz in (1.5, 12.0, 22.5):
    dz = 25 - zz
    lo = math.sqrt(max(35**2 - dz**2, 0)); hi = math.sqrt(max(40**2 - dz**2, 0))
    print(f"   UT height {zz}: feasible 2D range [{lo:.1f}, {hi:.1f}] m")
# default gen path (max_bs_ut_dist=None) is fine
ut4, _, _ = grid(50, 20, 35.0, min_ut_height=1.5, max_ut_height=22.5)
d34 = torch.linalg.norm(ut4 - grid.cell_loc[None, :, None, None, :], dim=-1)
print(f"default max_bs_ut_dist: 3D dist min {d34.min():.2f} m, NaN {torch.isnan(ut4).any().item()}")

# ---------------- Finding 18 ----------------
print("\n--- Finding 18 ---")


def mirror_centres_from_show(grid):
    created = []
    orig_init = HexGrid.__init__

    def rec_init(self, *a, **k):
        orig_init(self, *a, **k)
        created.append(self)

    HexGrid.__init__ = rec_init
    try:
        fig = grid.show(show_mirrors=True)
    finally:
        HexGrid.__init__ = orig_init
    import matplotlib.pyplot as plt
    plt.close(fig)
    return torch.stack([g.cell_loc[0, :2] for g in created])


for kw in (dict(center_loc=(0, 0)), dict(center_loc=(1, 0)), dict(center_loc=(1, 1), center_loc_type="axial"),
           dict(center_loc=(2, 0))):
    g = HexGrid(num_rings=1, cell_radius=1.0, **kw)
    shown = mirror_centres_from_show(g)
    used = g.mirror_cell_loc[0, 1:, :2]
    ok = torch.allclose(shown, used, atol=1e-4)
    print(f"{kw}: plotted mirror centres == mirror_cell_loc used by call(): {ok}; first plotted {shown[0].tolist()} vs used {used[0].tolist()}; "
          f"shift plotted {(shown[0]-g.cell_loc[0,:2]).tolist()} vs used {(used[0]-g.cell_loc[0,:2]).tolist()}")
