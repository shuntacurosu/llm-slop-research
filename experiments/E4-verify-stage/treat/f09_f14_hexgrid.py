"""Finding 9 (NaN / min-distance violation when max_bs_ut_dist < height diff)
and Finding 14 (wraparound_dist is 3D, docstring says X-Y)."""
import inspect, textwrap, torch
import sionna.sys.topology as topo
from sionna.sys import HexGrid, gen_hexgrid_topology
from sionna.phy import config

print("topology from:", topo.__file__)
torch.set_printoptions(precision=3, sci_mode=False)
orig_call = topo.HexGrid.call

# ---------- Finding 9 ----------
print("== Finding 9")
config.seed = 1
g = HexGrid(isd=500, cell_height=25, num_rings=1, precision="double")
ut, mir, wd = g(batch_size=1, num_ut_per_sector=2, min_bs_ut_dist=10, max_bs_ut_dist=20,
               min_ut_height=1.5, max_ut_height=22.5)
print("case A (min 10, max 20): any NaN in ut_loc x,y:", torch.isnan(ut[..., :2]).any().item(),
      " all NaN:", torch.isnan(ut[..., :2]).all().item(), " NaN in z:", torch.isnan(ut[..., 2]).any().item())
print("   NaN in wraparound_dist:", torch.isnan(wd).any().item())

config.seed = 1
ut, mir, wd = g(batch_size=50, num_ut_per_sector=20, min_bs_ut_dist=35, max_bs_ut_dist=40,
               min_ut_height=1.5, max_ut_height=22.5)
cl = g.cell_loc  # [cells, 3]
d3 = torch.linalg.norm(ut - cl[None, :, None, None, :], dim=-1)
d2 = torch.linalg.norm(ut[..., :2] - cl[None, :, None, None, :2], dim=-1)
print(f"case B (min 35, max 40): 2D dist range [{d2.min():.2f}, {d2.max():.2f}] m; "
      f"3D dist range [{d3.min():.2f}, {d3.max():.2f}] m; frac 3D<35: {(d3<35).double().mean()*100:.1f}%; "
      f"frac 3D>40: {(d3>40).double().mean()*100:.1f}%")
hi = ut[..., 2] > 21.5
print(f"   UTs with height>21.5 m: 3D dist range [{d3[hi].min():.2f}, {d3[hi].max():.2f}] m, frac <35: "
      f"{(d3[hi]<35).double().mean()*100:.1f}%")

# Public API path (gen_hexgrid_topology, UMa defaults: BS 25 m, UT 1.5..22.5 m)
config.seed = 1
t = gen_hexgrid_topology(batch_size=1, num_rings=1, num_ut_per_sector=2, scenario="uma",
                         min_bs_ut_dist=10.0, max_bs_ut_dist=20.0, precision="double")
print("gen_hexgrid_topology('uma', min_bs_ut_dist=10, max_bs_ut_dist=20): NaN in ut_loc:", torch.isnan(t[0]).any().item(),
      "; NaN in bs_virtual_loc:", torch.isnan(t[7]).any().item())

# Control: clamp r_max2 to >= r_min2 (cause removed) -> no NaN
src = textwrap.dedent(inspect.getsource(orig_call))
old = "    r_max = torch.minimum(r_max, torch.sqrt(r_max2))\n"
new = "    r_max = torch.minimum(r_max, torch.sqrt(torch.clamp(r_max2, min=r_min2)))\n    _HITS.append(1)\n"
assert src.count(old) == 1
ns = dict(vars(topo)); ns["_HITS"] = []
exec(compile(src.replace(old, new), "patched_call", "exec"), ns)
topo.HexGrid.call = ns["call"]
try:
    config.seed = 1
    ut2, _, _ = g(batch_size=1, num_ut_per_sector=2, min_bs_ut_dist=10, max_bs_ut_dist=20,
                  min_ut_height=1.5, max_ut_height=22.5)
finally:
    topo.HexGrid.call = orig_call
print("control (r_max2 clamped): patch hits", len(ns["_HITS"]), "; NaN in ut_loc:", torch.isnan(ut2).any().item())

# ---------- Finding 14 ----------
print("== Finding 14")
config.seed = 3
g = HexGrid(isd=500, cell_height=25, num_rings=1, precision="double")
ut, mir, wd = g(batch_size=2, num_ut_per_sector=5, min_bs_ut_dist=35, min_ut_height=1.5, max_ut_height=1.5)
# mir: [..., num_cells, 3], ut: [..., 3]
d3 = torch.linalg.norm(mir - ut.unsqueeze(-2), dim=-1)
d2 = torch.linalg.norm(mir[..., :2] - ut[..., :2].unsqueeze(-2), dim=-1)
print("max |wraparound_dist - 3D dist| =", (wd - d3).abs().max().item())
print("max |wraparound_dist - 2D dist| =", (wd - d2).abs().max().item())
# own-cell example nearest to 35 m 2D
own = torch.arange(7)
d2own = d2[0, :, :, :, :].diagonal(dim1=0, dim2=-1) if False else None
i = torch.argmin(d2.flatten())
print(f"example: 2D={d2.flatten()[i]:.2f} m, returned wraparound_dist={wd.flatten()[i]:.2f} m, "
      f"sqrt(2D^2+23.5^2)={(d2.flatten()[i]**2+23.5**2).sqrt():.2f}")
# argmin: does using 2D change the chosen mirror?  Recompute 2D distances to all 7 mirrors
ub = ut[..., None, None, :]
m = g.mirror_cell_loc[None, None, None, None]
idx3 = torch.linalg.norm(ub - m, dim=-1).argmin(-1)
idx2 = torch.linalg.norm(ub[..., :2] - m[..., :2], dim=-1).argmin(-1)
print("mirror selection identical for 2D vs 3D:", torch.equal(idx3, idx2))
# gen_hexgrid_topology: is wraparound_dist returned?
print("gen_hexgrid_topology returns", len(gen_hexgrid_topology(1, 1, 1, "uma")), "items (wraparound_dist not among them: see topology.py:1322)")
