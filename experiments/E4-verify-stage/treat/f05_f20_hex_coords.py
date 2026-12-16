"""Finding 5 (euclid2offset truncation) and Finding 20 (show(show_mirrors) offset arithmetic)."""
import math, itertools, torch
import matplotlib
matplotlib.use("Agg")
import sionna.sys.topology as topo
from sionna.sys import HexGrid, convert_hex_coord
from sionna.sys.topology import Hexagon

print("topology from:", topo.__file__)
torch.set_printoptions(precision=4, sci_mode=False)

# ---------------- Finding 5 ----------------
print("== Finding 5")
R = 500 / math.sqrt(3)
for prec in ("single", "double"):
    h = Hexagon(R, coord=(1299.03, 250.0), coord_type="euclid", precision=prec)
    print(f"[{prec}] Hexagon(R=288.675, coord=(1299.03, 250.0), 'euclid') -> offset {h.coord_offset.tolist()}, "
          f"euclid {[round(v, 2) for v in h.coord_euclid.tolist()]}")
    print(f"   exact centre of offset (3,0): {convert_hex_coord(torch.tensor([3, 0]), 'offset2euclid', hex_radius=R, precision=prec).tolist()}")
g = HexGrid(cell_radius=R, num_rings=1, center_loc=(1299.03, 250.0), center_loc_type="euclid", precision="double")
print("HexGrid(center_loc=(1299.03,250), 'euclid') -> cell_loc[0] =", [round(v, 2) for v in g.cell_loc[0].tolist()])

# Round trip of EXACT centres (contract-conforming inputs): offset -> euclid -> offset
for prec, rad in itertools.product(("single", "double"), (1.0, R, 100.0)):
    offs = torch.tensor([[c, r] for c in range(-6, 7) for r in range(-6, 7)], dtype=torch.int32)
    eu = convert_hex_coord(offs, "offset2euclid", hex_radius=rad, precision=prec)
    back = convert_hex_coord(eu, "euclid2offset", hex_radius=rad, precision=prec)
    bad = (back.cpu() != offs).any(-1)
    ex = offs[bad][:4].tolist()
    print(f"[{prec}, R={rad:.3f}] exact-centre round trip mismatches: {int(bad.sum())}/{len(offs)}; examples {ex}"
          + (f" -> {back.cpu()[bad][:4].tolist()}" if bad.any() else ""))

# Control: nearest-hex rounding via axial/cube coordinates
def euclid2offset_round(xy, rad):
    x, y = xy[..., 0], xy[..., 1]
    q = x / (1.5 * rad)
    r = (y - q * math.sqrt(3) / 2 * rad) / (math.sqrt(3) * rad)  # axial basis of the docstring
    # cube rounding
    xq, zq = q, r
    yq = -xq - zq
    rx, ry, rz = torch.round(xq), torch.round(yq), torch.round(zq)
    dx, dy, dz = (rx - xq).abs(), (ry - yq).abs(), (rz - zq).abs()
    rx = torch.where((dx > dy) & (dx > dz), -ry - rz, rx)
    rz = torch.where(~((dx > dy) & (dx > dz)) & ~(dy > dz), -rx - ry, rz)
    ax = torch.stack([rx, rz], -1).to(torch.int32)
    return convert_hex_coord(ax, "axial2offset")
print("control (cube rounding) for (1299.03, 250.0):", euclid2offset_round(torch.tensor([1299.03, 250.0], dtype=torch.float64), R).tolist())
# sanity: control round trip of exact centres
offs = torch.tensor([[c, r] for c in range(-6, 7) for r in range(-6, 7)], dtype=torch.int32)
eu = convert_hex_coord(offs, "offset2euclid", hex_radius=R, precision="single")
print("control round-trip mismatches (single):", int((euclid2offset_round(eu.double().cpu(), R).cpu() != offs).any(-1).sum()))
# perturbation scan: points within 0.1*R of a centre that snap to a different cell (current impl)
torch.manual_seed(0)
c = offs[torch.randint(0, len(offs), (20000,))]
eu = convert_hex_coord(c, "offset2euclid", hex_radius=R, precision="double").cpu()
ang = torch.rand(20000, dtype=torch.float64) * 2 * math.pi
pt = eu + 0.1 * R * torch.stack([torch.cos(ang), torch.sin(ang)], -1)
back = convert_hex_coord(pt, "euclid2offset", hex_radius=R, precision="double").cpu()
print(f"points at 0.1R from a centre snapped to a different cell: {100*(back != c).any(-1).double().mean():.1f}% (current), "
      f"{100*(euclid2offset_round(pt, R).cpu() != c).any(-1).double().mean():.1f}% (control)")

# ---------------- Finding 20 ----------------
print("== Finding 20")
def mirror_centres_from_plot(g):
    fig = g.show(show_mirrors=True)
    ax = fig.gca()
    red = [l for l in ax.lines if l.get_color() == "r" and l.get_marker() == "."]
    # first mirror grid's centre cell is the first red '.' line
    return [(round(float(l.get_xdata()[0]), 3), round(float(l.get_ydata()[0]), 3)) for l in red[::7]]

for kw in (dict(center_loc=(0, 0)), dict(center_loc=(1, 0)),
           dict(center_loc=(1.5, 0.8660254), center_loc_type="euclid"), dict(center_loc=(1, 0), center_loc_type="axial")):
    g = HexGrid(cell_radius=1, num_rings=1, precision="double", **kw)
    drawn = mirror_centres_from_plot(g)
    true = [tuple(round(v, 3) for v in g.mirror_cell_loc[0, k, :2].tolist()) for k in range(1, 7)]
    print(f"{kw}: base centre {tuple(round(v,3) for v in g.cell_loc[0,:2].tolist())}")
    print(f"    drawn mirror-grid centres: {drawn}")
    print(f"    mirror_cell_loc (used in computation): {true}")
    print(f"    match: {drawn == true}")
