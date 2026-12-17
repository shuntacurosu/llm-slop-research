"""Finding 20: is the misplacement visible in the plot (overlaps / duplicates)?"""
import matplotlib; matplotlib.use("Agg")
import numpy as np, warnings
warnings.filterwarnings("ignore")
import sionna.sys.topology as topo
from sionna.sys import HexGrid
print("topology imported from:", topo.__file__)
def centers(fig, color):
    return np.array([(float(np.ravel(l.get_data()[0])[0]), float(np.ravel(l.get_data()[1])[0]))
                     for l in fig.gca().get_lines() if l.get_marker() == "." and l.get_color() == color])
for tag, kw in [("offset (0,0)", dict(center_loc=(0, 0))), ("offset (1,0)", dict(center_loc=(1, 0))),
                ("offset (3,1) nr2", dict(center_loc=(3, 1), num_rings=2))]:
    args = dict(num_rings=1, cell_radius=10.0); args.update(kw)
    g = HexGrid(**args)
    fig = g.show(show_mirrors=True)
    red, blue = centers(fig, "r"), centers(fig, "b")
    allc = np.vstack([red, blue])
    d = np.linalg.norm(allc[:, None] - allc[None], axis=-1) + np.eye(len(allc)) * 1e9
    dup = int((d.min(1) < 1e-3).sum())
    print(f"[{tag}] drawn centres {len(allc)}, centres coinciding with another drawn centre: {dup}")
