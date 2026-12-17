"""Finding 7: HexGrid UT drop uniformity within a sector."""
import math, numpy as np, torch
from common import header
from sionna.sys import HexGrid, gen_hexgrid_topology
from sionna.phy import config
header(HexGrid, gen_hexgrid_topology)
config.seed = 2024
R = 1.0; isd = math.sqrt(3) * R
grid = HexGrid(num_rings=1, cell_radius=R, device="cpu", precision="double")
N = 200000
ut, _, _ = grid(batch_size=N // 21 + 1, num_ut_per_sector=1, min_bs_ut_dist=0.0)
ut = ut.numpy()  # [B, cells, 3, 1, 3]
cells = grid.cell_loc.numpy()[:, :2]
rel = (ut[..., :2] - cells[None, :, None, None, :]).reshape(-1, 3, 2) if False else (ut[..., 0, :2] - cells[None, :, None, :])  # [B, cells, 3, 2]
ang = (np.degrees(np.arctan2(rel[..., 1], rel[..., 0])) - np.array([0, 120, 240])[None, None, :]) % 360  # local angle within sector [0,120)
ang = ang.reshape(-1); n = ang.size
print("[F7] samples:", n, " local-angle range:", ang.min().round(3), ang.max().round(3))
# exact area of wedge [p1,p2] (deg) of a flat-top hexagon sector, edge-midpoints at 30 and 90 deg
def _seg(p1, p2, c, K):
    return K * (math.tan(math.radians(p2 - c)) - math.tan(math.radians(p1 - c))) if p2 > p1 else 0.0
def wedge_area(p1, p2, half_isd=None, rmin=0.0):
    half_isd = isd / 2 if half_isd is None else half_isd
    K = half_isd ** 2 / 2  # integral of r_max^2/2 dphi with r_max = half_isd / cos(phi - c)
    hexpart = _seg(max(p1, 0), min(p2, 60), 30, K) + _seg(max(p1, 60), min(p2, 120), 90, K)
    return hexpart - 0.5 * rmin ** 2 * math.radians(p2 - p1)
sector_area = wedge_area(0, 60) + wedge_area(60, 120)
print("[F7] sector area check:", round(sector_area, 6), "expected hex/3 =", round(3 * math.sqrt(3) / 2 * R**2 / 3, 6))
rows = []
for p1, p2, lab in [(25, 35, "edge-mid 25-35"), (55, 60, "corner 55-60"), (60, 65, "corner 60-65"), (0, 5, "corner 0-5"), (85, 95, "edge-mid 85-95")]:
    cnt = ((ang >= p1) & (ang < p2)).sum()
    exp = n * wedge_area(p1, p2) / sector_area
    rel_d = cnt / exp
    se = math.sqrt(cnt) / exp
    rows.append((lab, cnt, exp, rel_d, se))
    print(f"[F7] wedge {lab:16s}: count={cnt:6d} expected(uniform)={exp:9.1f}  density/uniform = {rel_d:.4f} +- {se:.4f} (1 s.e., Poisson)")
print("[F7] ratio edge-mid(25-35)/corner(55-60) = %.3f ; theory for this sampler (r_min=0) = <cos^-2> ratio" % (rows[0][3] / rows[1][3]))
# theoretical density for this sampler: p(area) ∝ 1/r_max(phi)^2 -> ratio max/min = 4/3
print("[F7] theoretical pointwise max/min density ratio = 1/cos^2(30deg) = %.4f" % (1 / math.cos(math.radians(30)) ** 2))

# Reference: exact uniform sampling in the sector (rejection), same N, then compare a user-level statistic
rng = np.random.default_rng(0)
def uniform_sector(m):
    out = []
    while sum(len(o) for o in out) < m:
        x = rng.uniform(-R, R, size=(4 * m, 2))
        a = np.degrees(np.arctan2(x[:, 1], x[:, 0])) % 360
        # inside flat-top hexagon: |y| <= sqrt3/2 R and sqrt3|x| + |y| <= sqrt3 R
        inside = (np.abs(x[:, 1]) <= math.sqrt(3) / 2 * R) & (math.sqrt(3) * np.abs(x[:, 0]) + np.abs(x[:, 1]) <= math.sqrt(3) * R)
        out.append(x[inside & (a < 120)])
    return np.concatenate(out)[:m]
ref = uniform_sector(n)
d_code = np.linalg.norm(rel.reshape(-1, 2), axis=-1)
d_ref = np.linalg.norm(ref, axis=-1)
print(f"[F7] mean 2D distance / R: HexGrid={d_code.mean():.4f} +- {d_code.std()/math.sqrt(n):.4f}, exact-uniform={d_ref.mean():.4f} +- {d_ref.std()/math.sqrt(n):.4f}")
from scipy.stats import ks_2samp
ks = ks_2samp(d_code, d_ref)
print(f"[F7] KS distance-to-BS HexGrid vs uniform: D={ks.statistic:.4f}, p={ks.pvalue:.2e}")
ang_ref = np.degrees(np.arctan2(ref[:, 1], ref[:, 0])) % 360
ks2 = ks_2samp(ang, ang_ref)
print(f"[F7] KS angle HexGrid vs uniform: D={ks2.statistic:.4f}, p={ks2.pvalue:.2e}")
for q in [0.9]:
    t = q * isd / 2
    print(f"[F7] fraction with d > {q}*isd/2: HexGrid={np.mean(d_code > t):.4f}, uniform={np.mean(d_ref > t):.4f}")

# Same through the public default path gen_hexgrid_topology('umi') (min_bs_ut_dist=10m, isd=200)
config.seed = 7
topo = gen_hexgrid_topology(batch_size=2000, num_rings=1, num_ut_per_sector=5, scenario="umi", device="cpu", precision="double", return_grid=True)
ut_loc = topo[0].numpy(); g = topo[-1]
cells = g.cell_loc.numpy()[:, :2]
U = ut_loc.shape[1]; home = np.repeat(np.arange(7), 15)
sec = np.tile(np.repeat(np.arange(3), 5), 7)
relu = ut_loc[:, :, :2] - cells[home][None]
angu = (np.degrees(np.arctan2(relu[..., 1], relu[..., 0])) - 120 * sec[None]) % 360
angu = angu.reshape(-1); nn = angu.size
isd_u = float(g.isd); Ru = isd_u / math.sqrt(3); rmin = math.sqrt(10.0**2 - 0)  # bs 10m, ut 1.5m -> r_min2 = 10^2 - 8.5^2
rmin = math.sqrt(10.0**2 - 8.5**2)
def wedge_area_u(p1, p2):
    return wedge_area(p1, p2, half_isd=isd_u / 2, rmin=rmin)
sa = wedge_area_u(0, 60) + wedge_area_u(60, 120)
for p1, p2, lab in [(25, 35, "edge-mid 25-35"), (55, 60, "corner 55-60"), (0, 5, "corner 0-5")]:
    cnt = ((angu >= p1) & (angu < p2)).sum(); exp = nn * wedge_area_u(p1, p2) / sa
    print(f"[F7-umi] gen_hexgrid_topology('umi'): wedge {lab:15s} density/uniform = {cnt/exp:.4f} +- {math.sqrt(cnt)/exp:.4f}  (n={nn})")
