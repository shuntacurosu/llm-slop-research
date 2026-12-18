# Finding 5: negative min_bs_ut_dist
import sys, math, torch
sys.path.insert(0, "D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/slop-exp")
from common import *
import sionna.sys.topology as topo_mod
print("topology module:", topo_mod.__file__)
variant = sys.argv[1] if len(sys.argv) > 1 else "head"
if variant == "patched":
    p = make_patched(topo_mod.__file__, EXP + "/topology_f5_patched.py", [(
        "        r_min2 = torch.clamp(min_bs_ut_dist**2 - dist_z2, min=0.0)",
        "        r_min2 = torch.clamp(torch.clamp(min_bs_ut_dist, min=0.0)**2 - dist_z2, min=0.0)")])
    topo_mod = load_module_from(p, "topology_f5_patched")
    print("patched module:", topo_mod.__file__)
HexGrid = topo_mod.HexGrid
from sionna.phy import config

for h, (umin, umax) in [(0.0, (0.0, 0.0)), (10.0, (1.5, 1.5))]:
    for md in [-30.0, 0.0, 30.0]:
        config.seed = 3
        g = HexGrid(num_rings=1, isd=200, cell_height=h, precision="double", device="cpu")
        try:
            ut, _, _ = g(50, 10, md, min_ut_height=umin, max_ut_height=umax)
        except Exception as e:
            print(f"cell_height={h} min_bs_ut_dist={md}: EXC {type(e).__name__}: {e}")
            continue
        cl = g.cell_loc.reshape(1, -1, 1, 1, 3)
        d3 = torch.linalg.norm(ut - cl, dim=-1)
        print(f"cell_height={h} min_bs_ut_dist={md:+.0f}: n={d3.numel()} min3D={d3.min().item():.3f} "
              f"frac3D<30={100*(d3<30).double().mean().item():.2f}%")
# reported case
config.seed = 0
g = HexGrid(num_rings=1, isd=200, cell_height=0, precision="double", device="cpu")
ut, _, _ = g(1, 10, -30.0)
d3 = torch.linalg.norm(ut - g.cell_loc.reshape(1, -1, 1, 1, 3), dim=-1)
print("reported case grid(1,10,-30.0): min3D=%.3f" % d3.min().item())
