"""Verify #7 (HexGrid UT drop non-uniform), #8 (euclid2offset truncation), #12 (r_max2 unchecked), #18 (show mirrors)."""
import math
import warnings
import matplotlib
matplotlib.use("Agg")
import numpy as np
import torch
import sionna.sys.topology as T
from sionna.phy import config
from sionna.sys import HexGrid, convert_hex_coord, gen_hexgrid_topology
from sionna.sys.topology import Hexagon

config.device = "cpu"
config.seed = 3
print("topology from:", T.__file__)

# ===================================================================== #8
print("== #8")
for prec in ("single", "double"):
    for R in (1.0, 0.1, 288.675):
        bad = []
        tot = 0
        for col in range(-6, 7):
            for row in range(-6, 7):
                off = torch.tensor([col, row])
                e = convert_hex_coord(off, "offset2euclid", hex_radius=R, precision=prec)
                back = convert_hex_coord(e, "euclid2offset", hex_radius=R, precision=prec)
                tot += 1
                if back.tolist() != [col, row]:
                    bad.append(((col, row), tuple(back.tolist())))
        print(f"  {prec:6s} R={R:8.3f}: roundtrip failures {len(bad)}/{tot}; examples {bad[:4]}")
e11 = convert_hex_coord(torch.tensor([1, 1]), "offset2euclid", hex_radius=1.0, precision="single")
print("  offset (1,1) -> euclid", e11.tolist(), "-> offset", convert_hex_coord(e11, "euclid2offset", hex_radius=1.0, precision="single").tolist())
h = Hexagon(1.0, e11.tolist(), coord_type="euclid", precision="single")
print("  Hexagon(coord_type='euclid', coord=euclid(1,1)).coord_offset =", h.coord_offset.tolist(), " coord_euclid =", h.coord_euclid.tolist())
g = HexGrid(num_rings=1, cell_radius=1.0, center_loc=e11.tolist(), center_loc_type="euclid", precision="single")
print("  HexGrid(center_loc=euclid(1,1), 'euclid').cell_loc[0] =", g.cell_loc[0].tolist(), " (expected", e11.tolist(), ")")


# control: rounding conversion
def euclid2offset_round(coord, R):
    x, y = coord[..., 0], coord[..., 1]
    col = torch.round(x / (1.5 * R)).to(torch.int32)
    row = torch.round((y - (col % 2).to(x.dtype) * math.sqrt(3) * R / 2) / (math.sqrt(3) * R)).to(torch.int32)
    return torch.stack([col, row], -1)


fails = 0
for col in range(-6, 7):
    for row in range(-6, 7):
        e = convert_hex_coord(torch.tensor([col, row]), "offset2euclid", hex_radius=1.0, precision="single")
        fails += euclid2offset_round(e, 1.0).tolist() != [col, row]
print("  control (round) roundtrip failures single R=1:", fails)

# ===================================================================== #12
print("== #12")
grid = HexGrid(num_rings=1, isd=500.0, cell_height=25.0, precision="double")
for mx in (40.0, 20.0):
    try:
        ut, mir, wd = grid(200, 10, min_bs_ut_dist=35.0, max_bs_ut_dist=mx, min_ut_height=1.5, max_ut_height=22.5)
        cell = grid.cell_loc  # [num_cells, 3]
        d3 = torch.linalg.norm(ut - cell[None, :, None, None, :], dim=-1)
        nan = torch.isnan(ut).any(-1).double().mean().item()
        print(f"  max_bs_ut_dist={mx}: NaN fraction {nan:.3f}; 3D dist min {np.nanmin(d3.numpy()):.2f} max {np.nanmax(d3.numpy()):.2f}; "
              f"fraction d3<35: {(d3 < 35).double().mean():.3f}, d3>{mx}: {(d3 > mx).double().mean():.3f}")
    except Exception as ex:
        print(f"  max_bs_ut_dist={mx}: raised {type(ex).__name__}: {ex}")
# control: a feasible setting (default max -> cell radius)
ut, mir, wd = grid(200, 10, min_bs_ut_dist=35.0, min_ut_height=1.5, max_ut_height=22.5)
d3 = torch.linalg.norm(ut - grid.cell_loc[None, :, None, None, :], dim=-1)
print(f"  default max (cell radius {grid.cell_radius.item():.1f}): fraction d3<35: {(d3 < 35).double().mean():.4f}; NaN {torch.isnan(ut).any().item()}")
# public wrapper
try:
    topo = gen_hexgrid_topology(batch_size=2, num_rings=1, num_ut_per_sector=5, scenario="uma", min_bs_ut_dist=35.0, max_bs_ut_dist=20.0, precision="double")
    print("  gen_hexgrid_topology(uma, max=20): ut_loc NaN:", torch.isnan(topo[0]).any().item())
except Exception as ex:
    print("  gen_hexgrid_topology(uma, max=20) raised", type(ex).__name__, str(ex)[:150])

# ===================================================================== #7
print("== #7")
B = 4000
grid = HexGrid(num_rings=1, isd=math.sqrt(3.0), precision="double")  # cell radius 1
ut, _, _ = grid(B, 10, min_bs_ut_dist=0.0)
cell = grid.cell_loc[:, :2]
rel = (ut[..., :2] - cell[None, :, None, None, :])  # [B, cells, 3, n, 2]
ang = torch.rad2deg(torch.atan2(rel[..., 1], rel[..., 0])) % 360
r = rel.norm(dim=-1)
a0 = ang[:, :, 0].flatten()  # sector 0 angles in [0, 120]
r0 = r[:, :, 0].flatten()
print("  sector-0 angle range:", round(a0.min().item(), 2), round(a0.max().item(), 2), " N =", a0.numel())
apo = math.sqrt(3) / 2  # apothem for R=1


def rmax(theta_deg):
    th = np.deg2rad(theta_deg)
    rel_half = (th % (np.pi / 3)) - np.pi / 6  # offset from edge-midpoint direction (30, 90 deg)
    return apo / np.cos(rel_half)


def wedge_area(a, b, n=20001):
    t = np.linspace(a, b, n)
    return np.trapezoid(rmax(t) ** 2 / 2, np.deg2rad(t))


sector_area = wedge_area(0, 120)
print(f"  sector area {sector_area:.4f} (expected 2*sqrt(3)/2*... = {3 * math.sqrt(3) / 2 / 3:.4f})")


def norm_density(angles, a, b):
    cnt = ((angles >= a) & (angles < b)).sum().item()
    frac = cnt / angles.numel()
    expected = wedge_area(a, b) / sector_area
    return frac / expected, cnt


for (a, b) in ((25, 35), (55, 60), (0, 5), (85, 95)):
    d, c = norm_density(a0, a, b)
    print(f"  wedge [{a},{b}) deg: normalized area density {d:.3f} (count {c}; binomial SE ~{d / math.sqrt(c):.3f})")


# control: sample angle with density prop to r_max^2 - r_min^2 (rejection), r^2 uniform
def control_drop(n, gen):
    out = []
    while sum(x.shape[0] for x in out) < n:
        th = torch.rand(4 * n, generator=gen, dtype=torch.float64) * 120.0
        rm = torch.from_numpy(rmax(th.numpy()))
        acc = torch.rand(4 * n, generator=gen, dtype=torch.float64) < (rm ** 2 / 1.0)  # max r_max^2 = 1 at corners
        th = th[acc]
        rm = rm[acc]
        rr = torch.sqrt(torch.rand(th.shape[0], generator=gen, dtype=torch.float64)) * rm
        out.append(torch.stack([th, rr], -1))
    return torch.cat(out)[:n]


gen = torch.Generator().manual_seed(1)
ctl = control_drop(a0.numel(), gen)
for (a, b) in ((25, 35), (55, 60), (0, 5), (85, 95)):
    d, c = norm_density(ctl[:, 0], a, b)
    print(f"  control wedge [{a},{b}): normalized density {d:.3f} (count {c})")
# distance statistics (serving-cell 2D distance), code vs control vs exact uniform expectation
print(f"  mean 2D distance to own cell: code {r0.mean():.4f} +- {r0.std() / math.sqrt(r0.numel()):.4f}; control {ctl[:, 1].mean():.4f} +- {ctl[:, 1].std() / math.sqrt(ctl.shape[0]):.4f} (R=1)")
print(f"  95th pct distance: code {r0.quantile(0.95):.4f}; control {ctl[:, 1].quantile(0.95):.4f}")
print(f"  fraction beyond 0.9R: code {(r0 > 0.9).double().mean():.4f}; control {(ctl[:, 1] > 0.9).double().mean():.4f}")

# geometric SIR proxy via public gen_hexgrid_topology distances (code) vs control redistribution is beyond scope;
# instead compare wraparound-distance based omni SIR on HexGrid output vs controlled points mapped into the same grid.
cells = grid.cell_loc[:, :2].double()
mir = grid.mirror_cell_loc[..., :2].double()  # [cells, 7, 2]


def sir_db(points):  # points: [N, 2] absolute positions
    d = torch.cdist(points, mir.reshape(-1, 2)).reshape(points.shape[0], mir.shape[0], 7).min(-1).values  # wraparound
    g = d.clamp_min(1e-3) ** (-3.76)
    s = g.max(1).values
    return 10 * torch.log10(s / (g.sum(1) - s))


# code points (all sectors, all cells)
pts_code = ut[..., :2].reshape(-1, 2)
# control points: place in sector 0..2 of each cell using controlled (theta, r)
nper = pts_code.shape[0] // (cells.shape[0] * 3)
gen = torch.Generator().manual_seed(2)
cp = []
for c in range(cells.shape[0]):
    for s in range(3):
        tr = control_drop(nper, gen)
        th = torch.deg2rad(tr[:, 0] + 120 * s)
        cp.append(cells[c] + torch.stack([tr[:, 1] * torch.cos(th), tr[:, 1] * torch.sin(th)], -1))
pts_ctl = torch.cat(cp)
for name, p in (("code", pts_code), ("control", pts_ctl)):
    s = sir_db(p[:200000])
    print(f"  [{name}] omni geometric SIR (PL exp 3.76, wraparound): median {s.median():.3f} dB, 5%-ile {s.quantile(0.05):.3f} dB, mean {s.mean():.3f} +- {s.std() / math.sqrt(s.numel()):.3f}")

# ===================================================================== #18
print("== #18")


def mirror_check(center, ctype):
    gg = HexGrid(num_rings=1, cell_radius=1.0, center_loc=center, center_loc_type=ctype, precision="double")
    fig = gg.show(show_mirrors=True)
    ax = fig.gca()
    red = []
    for ln in ax.get_lines():
        if ln.get_marker() == "." and ln.get_color() == "r":
            red.append(np.array([ln.get_xdata()[0], ln.get_ydata()[0]]))
    red = np.array(red)
    true = gg.mirror_cell_loc[:, 1:, :2].reshape(-1, 2).numpy()
    dd = np.min(np.linalg.norm(red[:, None, :] - true[None, :, :], axis=-1), axis=1)
    import matplotlib.pyplot as plt
    plt.close(fig)
    first = red[:7].mean(0) - gg.cell_loc[0, :2].numpy()
    return int((dd > 1e-6).sum()), len(red), first


for center, ctype in (((0, 0), "offset"), ((2, 0), "offset"), ((1, 0), "offset"), ((1, 0), "axial"),
                      ((1.5, 0.8660254037844386), "euclid")):
    nbad, n, first = mirror_check(center, ctype)
    print(f"  center {center} ({ctype}): plotted mirror centres not at true wraparound mirror positions: {nbad}/{n}; "
          f"first mirror grid shift (plotted) {np.round(first, 3).tolist()}")
gg = HexGrid(num_rings=1, cell_radius=1.0, center_loc=(1, 0))
print("  true first mirror displacement (euclid):", gg._mirror_displacements_euclid[1].tolist())
