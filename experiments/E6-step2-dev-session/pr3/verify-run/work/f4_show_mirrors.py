# Finding 4: HexGrid.show(show_mirrors=True) draws mirror grids at wrong places for non-(0,0) centers
import sys, torch, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, "D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/slop-exp")
from common import *
import sionna.sys.topology as topo_mod
print("topology module:", topo_mod.__file__)
variant = sys.argv[1] if len(sys.argv) > 1 else "head"
if variant == "patched":
    p = make_patched(topo_mod.__file__, EXP + "/topology_f4_patched.py", [(
        """                    center_loc=(
                        (self._center_loc[:2] + self._mirror_displacements_offset[rr + 1][:2])
                        .tolist()
                    ),
                    center_loc_type="offset",""",
        """                    center_loc=(
                        (self._grid[0].coord_euclid + self._mirror_displacements_euclid[rr + 1])
                        .tolist()
                    ),
                    center_loc_type="euclid",""")])
    topo_mod = load_module_from(p, "topology_f4_patched")
    print("patched module:", topo_mod.__file__)
HexGrid = topo_mod.HexGrid

def check(tag, **kw):
    g = HexGrid(num_rings=1, cell_radius=10, precision="double", device="cpu", **kw)
    fig = g.show(show_mirrors=True)
    ax = fig.gca()
    red = [l for l in ax.get_lines() if l.get_color() == "r" and len(l.get_xdata()) == 7]
    centers = []
    for l in red:
        x, y = l.get_xdata(), l.get_ydata()
        centers.append([sum(x[1:]) / 6.0, sum(y[1:]) / 6.0])
    centers = torch.tensor(centers, dtype=torch.float64)
    n = g.num_cells
    # expected: mirror grid rr = base cells + displacement rr+1 (same as used for mirror_cell_loc)
    exp = g.mirror_cell_loc[:, 1:, :2]  # [num_cells, 6, 2]
    offs = []
    for rr in range(6):
        drawn = centers[rr*n:(rr+1)*n]
        expected = exp[:, rr, :]
        offs.append(torch.linalg.norm(drawn - expected, dim=-1).max().item())
    print(f"[{tag}] red hexagons drawn={len(red)} (expected {6*n}); max offset per mirror grid [m]:",
          [round(o, 2) for o in offs])
    plt.close(fig)

check("center (0,0) offset")
check("center (1,0) offset", center_loc=(1, 0))
check("center (2,1) offset", center_loc=(2, 1))
check("center (1,-1) axial", center_loc=(1, -1), center_loc_type="axial")
check("center (30,0) euclid", center_loc=(30.0, 0.0), center_loc_type="euclid")
