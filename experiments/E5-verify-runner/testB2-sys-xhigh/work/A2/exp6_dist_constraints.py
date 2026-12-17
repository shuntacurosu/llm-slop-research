"""Finding 6: HexGrid.call with r_max2 < r_min2 (no validation).
Measures 2D/3D BS-UT distance of dropped UTs vs requested min/max, via
HexGrid.call and via public gen_hexgrid_topology. Control: patched call that
raises when r_max2 < r_min2 (reviewer's fix) and a feasible max (45 m)."""
import math, inspect, textwrap
import torch
import sionna, sionna.sys.topology as topo
from sionna.sys import HexGrid, gen_hexgrid_topology
from sionna.phy import config
print("sionna.sys.topology from", topo.__file__)
config.seed = 1234
torch.manual_seed(1234)

def own_cell_dists(grid, ut_loc):
    # ut_loc [B, C, 3, n, 3]; distance to own cell centre
    cell = grid.cell_loc.to(ut_loc.dtype)  # [C,3]
    d = ut_loc - cell[None, :, None, None, :]
    d2 = torch.linalg.vector_norm(d[..., :2], dim=-1)
    d3 = torch.linalg.vector_norm(d, dim=-1)
    return d2, d3

def report(tag, d2, d3, mn, mx):
    f = lambda x: x.float().mean().item()
    print(f"[{tag}] N={d2.numel()} d2D range=({d2.min():.3f},{d2.max():.3f}) d3D range=({d3.min():.3f},{d3.max():.3f})")
    print(f"   frac 2D<min={f(d2<mn):.4f}  frac 3D<min={f(d3<mn-1e-4):.4f}  frac 3D>max={f(d3>mx+1e-4):.4f}  frac 3D outside [min,max]={f((d3<mn-1e-4)|(d3>mx+1e-4)):.4f}  NaN={f(torch.isnan(d2)):.4f}")

# --- analytic recomputation of reported numbers ---
h_bs, hmin, hmax, mn, mx = 25., 1.5, 22.5, 35., 40.
dzmin = min(abs(h_bs-hmin), abs(h_bs-hmax)); dzmax = max(abs(h_bs-hmin), abs(h_bs-hmax))
print("dz_min", dzmin, "dz_max", dzmax, "r_min2", mn**2-dzmin**2, "r_max2", mx**2-dzmax**2,
      "sqrt", math.sqrt(mn**2-dzmin**2), math.sqrt(mx**2-dzmax**2))
print("threshold max for violation (UMa defaults, heights 1.5-22.5):", math.sqrt(mn**2 - dzmin**2 + dzmax**2))

# --- A: HexGrid.call, reported example ---
grid = HexGrid(isd=500., cell_height=25., num_rings=1, device="cpu")
ut, mirror, wd = grid(200, 10, 35., max_bs_ut_dist=40., min_ut_height=1.5, max_ut_height=22.5)
d2, d3 = own_cell_dists(grid, ut)
report("A HexGrid min35 max40 h1.5-22.5", d2, d3, 35., 40.)

# --- A-ctrl1: feasible max=45 (r_max2>=r_min2) -> no violation ---
ut, _, _ = grid(200, 10, 35., max_bs_ut_dist=45., min_ut_height=1.5, max_ut_height=22.5)
d2, d3 = own_cell_dists(grid, ut)
report("A-ctrl max45", d2, d3, 35., 45.)

# --- A-ctrl2: per-UT feasibility: for every height an annulus exists ---
hs = torch.linspace(1.5, 22.5, 1001, dtype=torch.float64)
dz = 25. - hs
lo = torch.sqrt(torch.clamp(35.**2 - dz**2, min=0)); hi = torch.sqrt(40.**2 - dz**2)
print("per-height feasible annulus exists for all heights:", bool((hi >= lo).all()), " min width", (hi-lo).min().item())

# --- B: public API gen_hexgrid_topology(scenario='uma', max_bs_ut_dist=40, max_ut_height=22.5) ---
config.seed = 99
out = gen_hexgrid_topology(batch_size=100, num_rings=1, num_ut_per_sector=10, scenario="uma",
                           max_bs_ut_dist=40., max_ut_height=22.5, device="cpu", precision="single")
ut_loc, bs_loc = out[0], out[1]
B, U, _ = ut_loc.shape
n = 10
serving = torch.arange(U) // n  # UT index -> sector BS index (bs_loc is repeat_interleave(3))
srv = bs_loc[:, serving, :]
dd = ut_loc - srv
d2 = torch.linalg.vector_norm(dd[..., :2], dim=-1); d3 = torch.linalg.vector_norm(dd, dim=-1)
report("B gen_hexgrid_topology uma max40 maxh22.5", d2, d3, 35., 40.)
# Control B: default heights (1.5..1.5) same max=40
out = gen_hexgrid_topology(batch_size=100, num_rings=1, num_ut_per_sector=10, scenario="uma",
                           max_bs_ut_dist=40., device="cpu", precision="single")
dd = out[0] - out[1][:, serving, :]
report("B-ctrl uma max40 default heights", torch.linalg.vector_norm(dd[..., :2], dim=-1), torch.linalg.vector_norm(dd, dim=-1), 35., 40.)

# --- C: patched call (reviewer fix: validate r_max2 >= r_min2) ---
src = textwrap.dedent(inspect.getsource(HexGrid.call))
marker = "        # Check the consistency of input parameters\n"
assert marker in src.replace("    def call", "def call", 1) or True
patched = src.replace(
    "# Check the consistency of input parameters",
    "check_tensor(r_max2 >= r_min2, 'PATCHED: r_max2 < r_min2 (infeasible min/max for height range)')\n    # Check the consistency of input parameters", 1)
assert patched != src, "patch did not apply"
ns = dict(vars(topo))
exec(patched, ns)
orig_call = HexGrid.call
HexGrid.call = ns["call"]
try:
    try:
        grid(10, 10, 35., max_bs_ut_dist=40., min_ut_height=1.5, max_ut_height=22.5)
        print("[C patched] no exception (unexpected)")
    except ValueError as e:
        print("[C patched] raised:", e)
    ut, _, _ = grid(10, 10, 35., max_bs_ut_dist=45., min_ut_height=1.5, max_ut_height=22.5)
    print("[C patched] feasible max45 still works, shape", tuple(ut.shape))
finally:
    HexGrid.call = orig_call

# --- D: NaN case ---
ut, mirror, wd = grid(4, 5, 10., max_bs_ut_dist=20., min_ut_height=1.5, max_ut_height=22.5)
print("[D HexGrid min10 max20 h1.5-22.5] NaN frac x,y:", torch.isnan(ut[..., :2]).float().mean().item(),
      " z:", torch.isnan(ut[..., 2]).float().mean().item(), " wraparound_dist NaN:", torch.isnan(wd).float().mean().item())
ut, mirror, wd = grid(4, 5, 10., max_bs_ut_dist=23.5, min_ut_height=1.5, max_ut_height=22.5)
print("[D boundary max=23.5] NaN frac x,y:", torch.isnan(ut[..., :2]).float().mean().item())
ut, mirror, wd = grid(4, 5, 10., max_bs_ut_dist=23.4, min_ut_height=1.5, max_ut_height=1.5)
print("[D default-like heights 1.5, max=23.4] NaN frac x,y:", torch.isnan(ut[..., :2]).float().mean().item())
out = gen_hexgrid_topology(batch_size=2, num_rings=1, num_ut_per_sector=3, scenario="uma",
                           min_bs_ut_dist=10., max_bs_ut_dist=20., device="cpu")
print("[D gen_hexgrid_topology uma min10 max20] ut_loc NaN frac:", torch.isnan(out[0]).float().mean().item(),
      " bs_virtual_loc NaN frac:", torch.isnan(out[7]).float().mean().item())
