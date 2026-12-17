"""new-A2-1: gen_hexgrid_topology defaults treat min_bs_ut_dist as 3D, giving 2D distances < min."""
import math, torch
import sionna.sys.topology as topo
from sionna.sys import gen_hexgrid_topology
from sionna.phy import config
print("sionna.sys.topology from", topo.__file__)
for sc, n in (("uma", 10), ("umi", 10), ("rma", 10)):
    config.seed = 1
    out = gen_hexgrid_topology(batch_size=200, num_rings=1, num_ut_per_sector=n, scenario=sc, device="cpu", precision="double")
    ut, bs = out[0], out[1]
    srv = bs[:, torch.arange(ut.shape[1]) // n, :]
    d = ut - srv
    d2 = torch.linalg.vector_norm(d[..., :2], dim=-1); d3 = torch.linalg.vector_norm(d, dim=-1)
    mn = {"uma": 35., "umi": 10., "rma": 35.}[sc]
    print(f"{sc}: N={d2.numel()} min d2D={d2.min():.3f}  min d3D={d3.min():.3f}  frac d2D<{mn}={ (d2<mn).double().mean():.4f}")
