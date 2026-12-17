"""Finding 7: effect of the non-uniform HexGrid drop on a geometry-SIR proxy (sector antenna + distance pathloss),
center-cell sector-1 UTs, HexGrid sampler vs exact uniform sampler. Seeds fixed; bootstrap s.e. of percentiles."""
import math, numpy as np, torch
from common import header
from sionna.sys import HexGrid
from sionna.phy import config
header(HexGrid)
config.seed = 11
isd = 200.0; R = isd / math.sqrt(3); h_bs, h_ut = 10.0, 1.5
g2 = HexGrid(num_rings=2, isd=isd, device="cpu", precision="double")
cells = g2.cell_loc.numpy()[:, :2]
yaws = np.radians([60.0, 180.0, 300.0])
g1 = HexGrid(num_rings=1, isd=isd, device="cpu", precision="double")
N = 150000
ut, _, _ = g1(batch_size=N // 21 + 1, num_ut_per_sector=1, min_bs_ut_dist=10.0, min_ut_height=1.5, max_ut_height=1.5)
ut = ut.numpy()
c1 = g1.cell_loc.numpy()[:, :2]
rel = ut[..., 0, :2] - c1[None, :, None, :]                      # [B, cells, 3, 2]
# rotate each sector's samples into sector 0 frame
rot = np.radians([0.0, -120.0, -240.0])
xs = []
for s in range(3):
    c, sn = math.cos(rot[s]), math.sin(rot[s])
    r = rel[:, :, s, :]
    xs.append(np.stack([c * r[..., 0] - sn * r[..., 1], sn * r[..., 0] + c * r[..., 1]], -1).reshape(-1, 2))
code_pts = np.concatenate(xs)
rng = np.random.default_rng(5)
def uniform_sector(m, rmin):
    out = []; tot = 0
    while tot < m:
        x = rng.uniform(-R, R, size=(4 * m, 2))
        a = np.degrees(np.arctan2(x[:, 1], x[:, 0])) % 360
        inside = (np.abs(x[:, 1]) <= math.sqrt(3) / 2 * R) & (math.sqrt(3) * np.abs(x[:, 0]) + np.abs(x[:, 1]) <= math.sqrt(3) * R)
        ok = inside & (a < 120) & (np.hypot(x[:, 0], x[:, 1]) >= rmin)
        out.append(x[ok]); tot += ok.sum()
    return np.concatenate(out)[:m]
ref_pts = uniform_sector(len(code_pts), math.sqrt(10.0**2 - 8.5**2))
def sir(pts):
    d = pts[:, None, :] - cells[None, :, :]                       # [n, cells, 2]
    d3 = np.sqrt((d**2).sum(-1) + (h_bs - h_ut) ** 2)
    pl = 35.3 * np.log10(d3)
    phi = np.degrees(np.arctan2(d[..., 1], d[..., 0]))[:, :, None] - np.degrees(yaws)[None, None, :]
    phi = (phi + 180) % 360 - 180
    A = -np.minimum(12 * (phi / 65.0) ** 2, 30.0)                 # [n, cells, 3]
    g = 10 ** ((A - pl[..., None]) / 10)
    s = g[:, 0, 0]
    return 10 * np.log10(s / (g.sum((1, 2)) - s))
a, b = sir(code_pts), sir(ref_pts)
q = [5, 50, 95]
def boot(x, q, B=200):
    idx = rng.integers(0, len(x), size=(B, len(x)))
    return np.percentile(x[idx], q, axis=1).std(axis=1)
print("[F7b] n =", len(a))
print("[F7b] SIR proxy percentiles", q, "HexGrid:", np.round(np.percentile(a, q), 3), "+-", np.round(boot(a, q), 3))
print("[F7b] SIR proxy percentiles", q, "uniform:", np.round(np.percentile(b, q), 3), "+-", np.round(boot(b, q), 3))
print("[F7b] mean SIR HexGrid %.3f +- %.3f dB, uniform %.3f +- %.3f dB" % (a.mean(), a.std() / math.sqrt(len(a)), b.mean(), b.std() / math.sqrt(len(b))))
from scipy.stats import ks_2samp
print("[F7b] KS SIR: D=%.4f p=%.2e" % ks_2samp(a, b))
