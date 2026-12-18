# Finding 3: drop_uts_in_sector is not uniform by area
import sys, math, torch
import sionna.phy.channel.utils as cu
from sionna.phy import config
from sionna.phy.utils import sample_bernoulli
print("utils module:", cu.__file__)
PI = math.pi
orig_drop = cu.drop_uts_in_sector

def frac_near_normal(xy, deg=15.0):
    ang = torch.atan2(xy[..., 1], xy[..., 0])
    # sector 0 half-triangle normals at pi/6 and pi/2
    d = torch.minimum((ang - PI/6).abs(), (ang - PI/2).abs())
    p = (d < math.radians(deg)).double().mean().item()
    return p, math.sqrt(p*(1-p)/xy[..., 0].numel())

def expected(a, rmin, deg=15.0):
    t = math.radians(deg)
    return (a*a*math.tan(t) - rmin*rmin*t) / (a*a*math.tan(PI/6) - rmin*rmin*PI/6)

calls = {"n": 0}
def drop_area_uniform(batch_size, num_ut, min_bs_ut_dist, isd, bs_height=0.0, ut_height=0.0,
                      precision=None, device=None):
    """Control: same as drop_uts_in_sector but |alpha| drawn by area (inverse CDF)."""
    calls["n"] += 1
    dtype = torch.float64
    g = torch.Generator().manual_seed(999)
    rmin = torch.as_tensor(min_bs_ut_dist, dtype=dtype)
    dz = abs(float(bs_height) - float(ut_height))
    rmin = torch.maximum(rmin, torch.tensor(dz, dtype=dtype))
    rmin2 = rmin**2 - dz**2
    a = torch.as_tensor(isd, dtype=dtype) * 0.5
    a2 = a**2
    shape = (batch_size, num_ut)
    u = torch.rand(shape, dtype=dtype, generator=g)
    tot = a2*math.tan(PI/6) - rmin2*PI/6
    target = u * tot
    lo = torch.zeros(shape, dtype=dtype); hi = torch.full(shape, PI/6, dtype=dtype)
    for _ in range(60):
        mid = (lo+hi)/2
        below = a2*torch.tan(mid) - rmin2*mid < target
        lo = torch.where(below, mid, lo); hi = torch.where(below, hi, mid)
    alpha_abs = (lo+hi)/2
    sign = torch.where(torch.rand(shape, dtype=dtype, generator=g) < 0.5, -1.0, 1.0)
    alpha_half = sign*alpha_abs
    rmax2 = a2 / torch.cos(alpha_half)**2
    d2 = rmin2 + torch.rand(shape, dtype=dtype, generator=g) * (rmax2 - rmin2)
    dist = torch.sqrt(d2)
    side = 2.0*(torch.rand(shape, dtype=dtype, generator=g) < 0.5).to(dtype) + 1.0
    alpha = alpha_half + side*PI/6
    return torch.stack([dist*torch.cos(alpha), dist*torch.sin(alpha)], dim=-1)

config.seed = 42
# (a) direct call as in the report
xy = orig_drop(200, 1000, 0.0, 2.0, precision="double", device="cpu")
p, se = frac_near_normal(xy)
print(f"[drop_uts_in_sector HEAD] n={xy[...,0].numel()} within15deg={100*p:.2f}% (SE {100*se:.2f}%) "
      f"expected-uniform={100*expected(1.0,0.0):.2f}%")
# local density ratio corner vs normal: count in thin angular bands at |alpha|<5deg and |alpha|>25deg, normalized by area
def band_density(xy, a, lo_deg, hi_deg):
    ang = torch.atan2(xy[...,1], xy[...,0])
    d = torch.minimum((ang - PI/6).abs(), (ang - PI/2).abs())
    cnt = ((d >= math.radians(lo_deg)) & (d < math.radians(hi_deg))).double().sum().item()
    area = 2 * 0.5*a*a*(math.tan(math.radians(hi_deg)) - math.tan(math.radians(lo_deg))) * 2  # both halves, both signs
    return cnt / area
dn = band_density(xy, 1.0, 0, 5); dc = band_density(xy, 1.0, 25, 30)
print(f"  density corner(25-30deg)/normal(0-5deg) = {dc/dn:.3f}  (uniform alpha theory ~ cos^2: {math.cos(math.radians(27.5))**2/math.cos(math.radians(2.5))**2:.3f})")
xy_c = drop_area_uniform(200, 1000, 0.0, 2.0)
p, se = frac_near_normal(xy_c)
dn = band_density(xy_c, 1.0, 0, 5); dc = band_density(xy_c, 1.0, 25, 30)
print(f"[control area-uniform]   within15deg={100*p:.2f}% (SE {100*se:.2f}%) density ratio={dc/dn:.3f}")

# (b) public API: gen_single_sector_topology (default UMi parameters)
config.seed = 7
ut, bs, *_ = cu.gen_single_sector_topology(batch_size=500, num_ut=400, scenario="umi", precision="double", device="cpu")
xy = ut[..., :2] - bs[..., :2]
p, se = frac_near_normal(xy)
d = torch.linalg.norm(xy, dim=-1)
print(f"[gen_single_sector_topology umi HEAD] n={d.numel()} within15deg={100*p:.2f}% (SE {100*se:.2f}%) "
      f"expected={100*expected(100.0,10.0):.2f}%  mean2D={d.mean().item():.3f} (SE {d.std().item()/math.sqrt(d.numel()):.3f}) "
      f"frac d2D>90m={100*(d>90).double().mean().item():.2f}%")
cu.drop_uts_in_sector = drop_area_uniform
ut, bs, *_ = cu.gen_single_sector_topology(batch_size=500, num_ut=400, scenario="umi", precision="double", device="cpu")
assert calls["n"] == 2, calls
xy = ut[..., :2] - bs[..., :2]
p, se = frac_near_normal(xy)
d = torch.linalg.norm(xy, dim=-1)
print(f"[gen_single_sector_topology umi CONTROL] patched-calls={calls['n']} within15deg={100*p:.2f}% (SE {100*se:.2f}%) "
      f"mean2D={d.mean().item():.3f} (SE {d.std().item()/math.sqrt(d.numel()):.3f}) frac d2D>90m={100*(d>90).double().mean().item():.2f}%")
# exact mean 2D distance for uniform-by-area in sector minus disc r_min=10 (numerical integration)
a, rmin = 100.0, 10.0
N = 200000
num = den = 0.0
for i in range(N):
    al = (i + 0.5) / N * PI/6
    rmax = a / math.cos(al)
    num += (rmax**3 - rmin**3) / 3
    den += (rmax**2 - rmin**2) / 2
print(f"exact mean2D (uniform by area) = {num/den:.3f}")
