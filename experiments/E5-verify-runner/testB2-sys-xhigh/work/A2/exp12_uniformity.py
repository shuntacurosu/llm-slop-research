"""Finding 12: is HexGrid's UT drop uniform over each sector?
Measures the angular distribution within each half-sector (alpha relative to
edge normal), the area density ratio at alpha~0 vs |alpha|~pi/6, and the
user-visible distance distributions. Control: patched call whose alpha_half is
drawn with density ~ r_max(alpha)^2 (tan(alpha) uniform) -> uniform by area."""
import math, inspect, textwrap
import torch
import sionna.sys.topology as topo
from sionna.sys import HexGrid, gen_hexgrid_topology
from sionna.phy import config
print("sionna.sys.topology from", topo.__file__)

ISD = 1.0
def drop(grid, B, n, seed):
    config.seed = seed
    ut, mirror, wd = grid(B, n, 0.0)
    rel = ut[..., :2] - grid.cell_loc[None, :, None, None, :2].to(ut.dtype)
    theta = torch.atan2(rel[..., 1], rel[..., 0]).double()
    r = torch.linalg.vector_norm(rel, dim=-1).double()
    alpha = torch.remainder(theta, math.pi / 3) - math.pi / 6   # angle from half-sector edge normal
    return alpha.flatten(), r.flatten(), wd

def stats(tag, alpha, r):
    N = alpha.numel()
    def frac_se(mask):
        p = mask.double().mean().item(); return p, math.sqrt(p * (1 - p) / N)
    # 1) fraction with |alpha| < pi/12  (code: 0.5, uniform-area: tan(pi/12)/tan(pi/6))
    p, se = frac_se(alpha.abs() < math.pi / 12)
    # 2) area density in narrow bins near alpha=0 and |alpha|=pi/6 (bin width w)
    w = math.pi / 60
    a = ISD / 2
    def dens(lo, hi, mask):
        # area of triangle wedge between angles lo..hi : (a^2/2)(tan hi - tan lo)
        area = 0.5 * a * a * (math.tan(hi) - math.tan(lo))
        cnt = mask.double().sum().item()
        return cnt / area, math.sqrt(cnt) / area
    d0, s0 = dens(-w / 2, w / 2, alpha.abs() < w / 2)
    m_edge = alpha.abs() > math.pi / 6 - w / 2
    dE, sE = dens(math.pi / 6 - w / 2, math.pi / 6, m_edge)
    dE, sE = dE / 2, sE / 2   # two symmetric bins
    ratio = d0 / dE; ratio_se = ratio * math.sqrt((s0 / d0) ** 2 + (sE / dE) ** 2)
    # 3) user-visible: P(r > isd/2) (corner caps), mean r, 95th pct r
    pc, sec = frac_se(r > a)
    mr = r.mean().item(); mr_se = r.std().item() / math.sqrt(N)
    q95 = torch.quantile(r[:2_000_000].float(), 0.95).item()
    print(f"[{tag}] N={N}")
    print(f"   P(|alpha|<pi/12) = {p:.5f} +- {se:.5f}")
    print(f"   density ratio alpha~0 / |alpha|~pi/6 (bin {w:.4f} rad) = {ratio:.4f} +- {ratio_se:.4f}")
    print(f"   P(r > isd/2) = {pc:.5f} +- {sec:.5f};  E[r]/isd = {mr:.5f} +- {mr_se:.5f};  q95(r)/isd = {q95:.5f}")
    return p, se

# exact expectations
print("expected P(|a|<pi/12): code(uniform alpha)=0.5, uniform-area=", math.tan(math.pi/12)/math.tan(math.pi/6))
print("expected point density ratio (r_min=0): code=", (1/math.cos(math.pi/6))**2, " uniform=1")
w = math.pi/60
code_bin_ratio = (math.tan(math.pi/6)-math.tan(math.pi/6-w/2)) / (math.tan(w/2)-math.tan(-w/2))
print("expected binned ratio for code with this bin width:", code_bin_ratio)
print("expected P(r>isd/2): uniform-area=", 1-math.pi*math.sqrt(3)/6, " code=", 0.5-0.5*math.sin(math.pi/3)/(math.pi/3))
print("expected E[r]/isd: code=", math.log(3)/math.pi, " uniform-area=", (2/3+math.log(math.sqrt(3)))*4*math.sqrt(3)/24)

grid = HexGrid(isd=ISD, num_rings=1, device="cpu", precision="double")
B, n = 2000, 100   # 2000*7*3*100 = 4.2M UTs
alpha, r = drop(grid, B, n, 7)[:2]
p_code, se_code = stats("as-is", alpha, r)

# ---- control: patch alpha_half sampling so tan(alpha) is uniform ----
src = textwrap.dedent(inspect.getsource(HexGrid.call))
old = ") * (PI / 3) - PI / 6"
assert src.count(old) == 1
patched = src.replace(old, ") * 0 + torch.atan((rand([batch_size, self.num_cells, 3, num_ut_per_sector], dtype=self.dtype, device=self.device, generator=generator) * 2 - 1) * math.tan(PI / 6))  # PATCHED", 1)
ns = dict(vars(topo)); ns["math"] = math
exec(patched, ns)
orig = HexGrid.call
HexGrid.call = ns["call"]
print("patch active:", "PATCHED" in inspect.getsource(ns["call"]) if False else HexGrid.call is not orig)
try:
    alpha_p, r_p = drop(grid, B, n, 7)[:2]
    p_pat, se_pat = stats("patched tan-uniform", alpha_p, r_p)
finally:
    HexGrid.call = orig
print(f"diff P(|alpha|<pi/12) as-is - patched = {p_code-p_pat:.5f}, combined SE = {math.hypot(se_code, se_pat):.5f}, z = {(p_code-p_pat)/math.hypot(se_code, se_pat):.1f}")

# ---- independent reference: rejection sampling uniform in the hexagon (numpy-free torch) ----
g = torch.Generator().manual_seed(11)
R = ISD / math.sqrt(3)
pts = (torch.rand(12_000_000, 2, generator=g, dtype=torch.float64) * 2 - 1) * R
# hexagon with vertices at 0,60,...deg: inside iff |projection on edge normals (30,90,150 deg)| <= isd/2
ok = torch.ones(pts.shape[0], dtype=torch.bool)
for deg in (30, 90, 150):
    t = math.radians(deg)
    ok &= (pts[:, 0] * math.cos(t) + pts[:, 1] * math.sin(t)).abs() <= ISD / 2
pts = pts[ok]
th = torch.atan2(pts[:, 1], pts[:, 0])
alpha_u = torch.remainder(th, math.pi / 3) - math.pi / 6
r_u = torch.linalg.vector_norm(pts, dim=-1)
stats("reference rejection-uniform", alpha_u, r_u)

# ---- user-visible via public API gen_hexgrid_topology (uma defaults) ----
config.seed = 3
out = gen_hexgrid_topology(batch_size=3000, num_rings=1, num_ut_per_sector=20, scenario="uma", device="cpu", precision="double")
ut_loc, bs_loc = out[0], out[1]
U = ut_loc.shape[1]
srv = bs_loc[:, torch.arange(U) // 20, :]
rel = (ut_loc - srv)[..., :2]
th = torch.atan2(rel[..., 1], rel[..., 0]).flatten()
a = torch.remainder(th, math.pi / 3) - math.pi / 6
N = a.numel(); pg = (a.abs() < math.pi / 12).double().mean().item()
print(f"[gen_hexgrid_topology uma defaults] N={N} P(|alpha|<pi/12) = {pg:.5f} +- {math.sqrt(pg*(1-pg)/N):.5f} (uniform-area expects ~{math.tan(math.pi/12)/math.tan(math.pi/6):.5f} for r_min->0)")
