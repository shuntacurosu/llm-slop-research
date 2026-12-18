# Finding 2: 2D UT-BS distance below 35 m in gen_hexgrid_topology(scenario='uma')
import sys, math, torch
import sionna.sys.topology as topo_mod
from sionna.phy import config
from sionna.phy.channel.utils import gen_single_sector_topology
print("topology module:", topo_mod.__file__)
config.seed = 1234
torch.manual_seed(1234)
B, NR, U = 400, 1, 50

def d2d_own_cell(ut_loc, bs_loc, U):
    n_ut = ut_loc.shape[1]
    idx = torch.arange(n_ut) // U          # serving sector BS index
    bs = bs_loc[:, idx, :2]
    return torch.linalg.norm(ut_loc[..., :2] - bs, dim=-1), torch.linalg.norm(ut_loc - bs_loc[:, idx, :], dim=-1)

def report(tag, **kw):
    out = topo_mod.gen_hexgrid_topology(batch_size=B, num_rings=NR, num_ut_per_sector=U,
                                        scenario="uma", precision="double", device="cpu", **kw)
    ut, bs = out[0], out[1]
    d2, d3 = d2d_own_cell(ut, bs, U)
    n = d2.numel()
    p = (d2 < 35).double().mean().item()
    se = math.sqrt(p * (1 - p) / n)
    print(f"[{tag}] n={n} min2D={d2.min().item():.3f} min3D={d3.min().item():.3f} "
          f"frac2D<35={100*p:.3f}% (SE {100*se:.3f}%)")

report("default uma")
# control: min distance chosen so that the 2D minimum is 35 m (sqrt(35^2+23.5^2))
report("control 2D-equivalent", min_bs_ut_dist=math.sqrt(35**2 + 23.5**2))

# analytical expectation for uniform-by-area drop, r_min = sqrt(35^2-23.5^2)
rmin = math.sqrt(35**2 - 23.5**2)
R = 500 / math.sqrt(3)
hex_area = 3 * math.sqrt(3) / 2 * R**2
print(f"analytic r_min2D={rmin:.3f}, P(2D<35)={100*math.pi*(35**2-rmin**2)/(hex_area-math.pi*rmin**2):.3f}%")

# same default in gen_single_sector_topology (uses drop_uts_in_sector without heights)
ut, bs, *_ = gen_single_sector_topology(batch_size=200, num_ut=100, scenario="uma", precision="double", device="cpu")
d2 = torch.linalg.norm(ut[..., :2] - bs[..., :2], dim=-1)
print(f"[gen_single_sector_topology uma] min2D={d2.min().item():.3f} frac2D<35={100*(d2<35).double().mean().item():.3f}%")
