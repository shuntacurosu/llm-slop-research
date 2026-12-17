"""Findings 8 (euclid2offset truncation), 12 (HexGrid r_max2 checks), 18 (show mirrors)."""
import math, numpy as np, torch, matplotlib
matplotlib.use("Agg")
from common import header
from sionna.sys import HexGrid, convert_hex_coord, gen_hexgrid_topology
from sionna.sys.topology import Hexagon
from sionna.phy import config
header(HexGrid, convert_hex_coord, Hexagon)

# ---------------- Finding 8 ----------------
for prec in ["single", "double"]:
    for radius in [1.0, 0.1, 10.0, 200 / math.sqrt(3), 500 / math.sqrt(3)]:
        bad = []
        total = 0
        for col in range(-6, 7):
            for row in range(-6, 7):
                off = torch.tensor([col, row])
                e = convert_hex_coord(off, "offset2euclid", hex_radius=radius, precision=prec, device="cpu")
                back = convert_hex_coord(e, "euclid2offset", hex_radius=radius, precision=prec, device="cpu")
                total += 1
                if back.tolist() != [col, row]:
                    bad.append(((col, row), tuple(back.tolist())))
        print(f"[F8] {prec} radius={radius:.4f}: round-trip failures {len(bad)}/{total}; examples {bad[:4]}")
e = convert_hex_coord(torch.tensor([1, 1]), "offset2euclid", hex_radius=1.0, precision="single", device="cpu")
print("[F8] offset (1,1) -> euclid", e.tolist(), "; x/dist_x =", (e[0] / (1.0 * 1.5)).item())
# public classes
h = Hexagon(1.0, coord=e.tolist(), coord_type="euclid", precision="single", device="cpu")
print("[F8] Hexagon(euclid of (1,1)).coord_offset =", h.coord_offset.tolist(), "coord_euclid =", h.coord_euclid.tolist())
g = HexGrid(num_rings=1, cell_radius=1.0, center_loc=e.tolist(), center_loc_type="euclid", precision="single", device="cpu")
g_ref = HexGrid(num_rings=1, cell_radius=1.0, center_loc=(1, 1), center_loc_type="offset", precision="single", device="cpu")
print("[F8] HexGrid(center euclid of (1,1)).cell_loc[0] =", g.cell_loc[0].tolist(), " vs offset (1,1) grid:", g_ref.cell_loc[0].tolist())
print("[F8] cell_loc max abs diff over grid:", (g.cell_loc - g_ref.cell_loc).abs().max().item())
# off-centre input (e.g. rounded decimals) – outside 'center coordinates' contract
e2 = torch.tensor([1.5, 2.598])  # (1,1) rounded to 3 decimals
print("[F8] euclid2offset((1.5, 2.598), r=1) ->", convert_hex_coord(e2, "euclid2offset", hex_radius=1.0, device="cpu").tolist())
e3 = torch.tensor([1.45, 2.6])
print("[F8] euclid2offset((1.45, 2.6), r=1) (near centre of (1,1)) ->", convert_hex_coord(e3, "euclid2offset", hex_radius=1.0, device="cpu").tolist())
# control: rounding version
def euclid2offset_round(xy, r):
    col = torch.round(xy[..., 0] / (1.5 * r))
    row = torch.round((xy[..., 1] - (col % 2) * r * math.sqrt(3) / 2) / (r * math.sqrt(3)))
    return torch.stack([col, row], -1).to(torch.int32)
print("[F8-control] rounding version on (1,1) float32 radius 1:", euclid2offset_round(e, 1.0).tolist())

# ---------------- Finding 12 ----------------
def drop(min_d, max_d, hmin, hmax, h_bs=25.0, isd=500.0):
    config.seed = 3
    g = HexGrid(num_rings=1, isd=isd, cell_height=h_bs, device="cpu", precision="double")
    ut, mirror, dist = g(batch_size=200, num_ut_per_sector=5, min_bs_ut_dist=min_d, max_bs_ut_dist=max_d, min_ut_height=hmin, max_ut_height=hmax)
    cells = g.cell_loc
    d3 = torch.linalg.norm(ut - cells[None, :, None, None, :], dim=-1)  # to own cell BS
    return ut, d3
for (mn, mx) in [(35.0, 40.0), (10.0, 20.0), (35.0, 20.0), (35.0, 60.0)]:
    try:
        ut, d3 = drop(mn, mx, 1.5, 22.5)
        nan = torch.isnan(ut).any(-1).float().mean().item()
        fin = d3[~torch.isnan(d3)]
        print(f"[F12] min={mn} max={mx} UT h 1.5-22.5 BS 25: NaN UT locs={nan*100:.1f}%; 3D dist range=[{fin.min().item():.2f},{fin.max().item():.2f}]; "
              f"below min={((fin < mn - 1e-9).float().mean().item())*100:.1f}%, above max={((fin > mx + 1e-9).float().mean().item())*100:.1f}%")
    except Exception as e:
        print(f"[F12] min={mn} max={mx}: raised {type(e).__name__}: {str(e)[:90]}")
dz_min, dz_max = 2.5, 23.5
print("[F12] r_min2 = 35^2-2.5^2 = %.2f ; r_max2 = 40^2-23.5^2 = %.2f ; 20^2-23.5^2 = %.2f" % (35**2 - dz_min**2, 40**2 - dz_max**2, 20**2 - dz_max**2))
# per-height feasibility of (35,40): for every dz in [2.5,23.5], [35^2-dz^2, 40^2-dz^2] non-empty
print("[F12] (35,40) feasible for every UT height individually:", all(40**2 - dz**2 >= max(35**2 - dz**2, 0) for dz in np.linspace(2.5, 23.5, 50)))
print("[F12] (10,20) feasible for UT height 1.5 (dz=23.5)?", 20 > 23.5)
# default gen_hexgrid_topology scenarios: r_max2 >= r_min2 ?
for sc in ["umi", "uma", "rma"]:
    config.seed = 1
    t = gen_hexgrid_topology(batch_size=50, num_rings=1, num_ut_per_sector=4, scenario=sc, device="cpu", precision="double", return_grid=True)
    ut = t[0]; g = t[-1]
    print(f"[F12] gen_hexgrid_topology('{sc}') defaults: NaN UT locs={torch.isnan(ut).any().item()}")

# ---------------- Finding 18 ----------------
import matplotlib.pyplot as plt
for center, ctype in [((0, 0), "offset"), ((1, 0), "offset"), ((2, 0), "offset"), ((1, 1), "axial")]:
    g = HexGrid(num_rings=1, cell_radius=1.0, center_loc=center, center_loc_type=ctype, device="cpu", precision="double")
    fig = g.show(show_mirrors=True)
    ax = fig.gca()
    red = []
    for ln in ax.lines:
        if ln.get_marker() == "." and ln.get_color() == "r":
            red.append(np.array([ln.get_xdata()[0], ln.get_ydata()[0]], float))
    red = np.array(red)
    exp = g.mirror_cell_loc[:, 1:, :2].reshape(-1, 2).numpy()
    def match(a, b):
        return all(np.min(np.linalg.norm(b - p, axis=1)) < 1e-6 for p in a)
    base = g.cell_loc[:, :2].numpy()
    overlap = sum(np.min(np.linalg.norm(base - p, axis=1)) < 1e-6 for p in red)
    print(f"[F18] center={center} ({ctype}): plotted mirror centres={len(red)}, all match mirror_cell_loc? {match(red, exp) and match(exp, red)}; "
          f"plotted mirror centres coinciding with base cells: {overlap}")
    plt.close(fig)
g = HexGrid(num_rings=1, cell_radius=1.0, center_loc=(1, 0), device="cpu", precision="double")
disp = g._mirror_displacements_offset[1]
print("[F18] center (1,0) + disp", disp.tolist(), "=", (g.center_loc + disp).tolist())
m = HexGrid(num_rings=1, cell_radius=1.0, center_loc=(g.center_loc + disp).tolist(), device="cpu", precision="double")
print("[F18] plotted first mirror centre shift:", (m.cell_loc[0, :2] - g.cell_loc[0, :2]).tolist(), " expected (mirror_cell_loc):",
      (g.mirror_cell_loc[0, 1, :2] - g.cell_loc[0, :2]).tolist())
