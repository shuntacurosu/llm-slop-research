"""Finding 20: HexGrid.show(show_mirrors=True) mirror grid placement."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import sionna.sys.topology as topo
from sionna.sys import HexGrid, convert_hex_coord

print("topology imported from:", topo.__file__)
ORIG_SHOW = HexGrid.show


def centers(fig, color):
    pts = []
    for ln in fig.gca().get_lines():
        if ln.get_marker() == "." and ln.get_color() == color:
            x, y = ln.get_data()
            pts.append((float(np.ravel(x)[0]), float(np.ravel(y)[0])))
    return np.array(pts)


def expected_mirrors(g):
    # what the wraparound actually uses: mirror_cell_loc[:, 1:, :2]
    return g.mirror_cell_loc[:, 1:, :2].reshape(-1, 2).double().numpy()


def compare(tag, g, show_fn):
    fig = show_fn(g, show_mirrors=True)
    red = centers(fig, "r")
    blue = centers(fig, "b")
    exp = expected_mirrors(g)
    # set comparison (order-free)
    d = np.linalg.norm(red[:, None, :] - exp[None, :, :], axis=-1).min(1)
    d2 = np.linalg.norm(exp[:, None, :] - red[None, :, :], axis=-1).min(1)
    ok = (d.max() < 1e-3) and (d2.max() < 1e-3)
    blue_ok = np.allclose(np.sort(blue, 0), np.sort(g.cell_loc[:, :2].double().numpy(), 0), atol=1e-4)
    print(f"[{tag}] base cells drawn correctly: {blue_ok}; #red centers {len(red)} vs expected {len(exp)}; "
          f"plotted mirrors == mirror_cell_loc: {ok}; plotted centres off by >1e-3: {(d > 1e-3).sum()}, max off {d.max():.2f}")
    plt.close(fig)
    return red


def fixed_show(self, show_mirrors=False, **kw):
    """Control: mirror centre = base centre (axial) + displacement (axial)."""
    fig = kw.pop("fig", None)
    if show_mirrors:
        center_axial = self._grid[0].coord_axial
        for rr in range(6):
            disp_axial = convert_hex_coord(self._mirror_displacements_offset[rr + 1], "offset2axial")
            gm = HexGrid(cell_radius=self._cell_radius.item(), num_rings=self._num_rings,
                         center_loc=(center_axial + disp_axial).tolist(), center_loc_type="axial")
            fig = ORIG_SHOW(gm, color="r", fig=fig, show_mirrors=False, label="mirror" if rr == 0 else None)
    return ORIG_SHOW(self, show_mirrors=False, fig=fig, **kw)


cases = [
    ("offset (0,0) nr=1", dict(num_rings=1, cell_radius=10.0, center_loc=(0, 0))),
    ("offset (1,0) nr=1", dict(num_rings=1, cell_radius=10.0, center_loc=(1, 0))),
    ("offset (2,0) nr=1 (even col)", dict(num_rings=1, cell_radius=10.0, center_loc=(2, 0))),
    ("offset (0,3) nr=2 (even col)", dict(num_rings=2, cell_radius=10.0, center_loc=(0, 3))),
    ("offset (3,1) nr=2", dict(num_rings=2, cell_radius=10.0, center_loc=(3, 1))),
    ("axial (2,0) nr=1", dict(num_rings=1, cell_radius=10.0, center_loc=(2, 0), center_loc_type="axial")),
    ("euclid (30,0) nr=1", dict(num_rings=1, cell_radius=10.0, center_loc=(30.0, 0.0), center_loc_type="euclid")),
]

for tag, kw in cases:
    g = HexGrid(**kw)
    compare(tag, g, ORIG_SHOW)

# the specific example: offset centre (1,0), nr=1, displacement (3,0)
g = HexGrid(num_rings=1, cell_radius=10.0, center_loc=(1, 0))
disp = g._mirror_displacements_offset[1]
code_center = (g.center_loc + disp).tolist()
true_axial = (g.grid[0].coord_axial + convert_hex_coord(disp, "offset2axial")).tolist()
true_offset = convert_hex_coord(torch.tensor(true_axial), "axial2offset").tolist()
print("\n[example] displacement offset", disp.tolist(), "axial", convert_hex_coord(disp, "offset2axial").tolist())
print("[example] code mirror centre (offset):", code_center, "| true mirror centre axial", true_axial, "= offset", true_offset)
print("[example] euclid: code", convert_hex_coord(torch.tensor(code_center), "offset2euclid", hex_radius=10.0).tolist(),
      "| mirror_cell_loc[0,1]", g.mirror_cell_loc[0, 1, :2].tolist())
ge = HexGrid(num_rings=1, cell_radius=10.0, center_loc=(30.0, 0.0), center_loc_type="euclid")
print("[example euclid] code passes center_loc", (ge.center_loc[:2] + ge._mirror_displacements_offset[1][:2]).tolist(),
      "as OFFSET; true mirror centre (euclid)", ge.mirror_cell_loc[0, 1, :2].tolist())

print("\n[control] fixed show:")
for tag, kw in cases:
    g = HexGrid(**kw)
    compare("CONTROL " + tag, g, fixed_show)
print("HexGrid.show restored:", HexGrid.show is ORIG_SHOW)
