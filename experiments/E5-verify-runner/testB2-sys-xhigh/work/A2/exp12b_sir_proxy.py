"""Finding 12 downstream: geometric SIR proxy from HexGrid's user-visible
wraparound_dist (pathloss ~ d^-3.76, own cell serving, all 7 cells interfering).
Compare as-is vs patched (tan-uniform alpha). 20 independent seeds -> SE of percentiles."""
import math, inspect, textwrap, statistics
import torch
import sionna.sys.topology as topo
from sionna.sys import HexGrid
from sionna.phy import config
print("sionna.sys.topology from", topo.__file__)
src = textwrap.dedent(inspect.getsource(HexGrid.call))
old = ") * (PI / 3) - PI / 6"; assert src.count(old) == 1
patched = src.replace(old, ") * 0 + torch.atan((rand([batch_size, self.num_cells, 3, num_ut_per_sector], dtype=self.dtype, device=self.device, generator=generator) * 2 - 1) * math.tan(PI / 6))", 1)
ns = dict(vars(topo)); ns["math"] = math; exec(patched, ns)
ORIG, PATCH = HexGrid.call, ns["call"]
grid = HexGrid(isd=500., num_rings=1, device="cpu", precision="double")
C = grid.num_cells
def sir_db(seed):
    config.seed = seed
    ut, _, wd = grid(200, 30, 10.0)            # wd [B,C,3,n,C]
    own = torch.arange(C).view(1, C, 1, 1, 1)
    pl = wd.clamp_min(1.0) ** -3.76
    sig = pl.gather(-1, own.expand(*pl.shape[:-1], 1)).squeeze(-1)
    sir = 10 * torch.log10(sig / (pl.sum(-1) - sig))
    return sir.flatten()
res = {}
for name, fn in (("as-is", ORIG), ("patched", PATCH)):
    HexGrid.call = fn
    p5, p50, mean = [], [], []
    for s in range(20):
        x = sir_db(1000 + s)
        p5.append(torch.quantile(x.float(), 0.05).item()); p50.append(torch.quantile(x.float(), 0.5).item()); mean.append(x.mean().item())
    HexGrid.call = ORIG
    res[name] = (p5, p50, mean)
    se = lambda v: statistics.stdev(v) / math.sqrt(len(v))
    print(f"[{name}] 20 seeds x {200*C*3*30} UTs: SIR p5={statistics.mean(p5):.3f}+-{se(p5):.3f} dB, p50={statistics.mean(p50):.3f}+-{se(p50):.3f} dB, mean={statistics.mean(mean):.3f}+-{se(mean):.3f} dB")
for i, k in enumerate(("p5", "p50", "mean")):
    a, b = res["as-is"][i], res["patched"][i]
    d = statistics.mean(a) - statistics.mean(b)
    s = math.hypot(statistics.stdev(a) / math.sqrt(20), statistics.stdev(b) / math.sqrt(20))
    print(f"diff {k}: {d:+.3f} dB (SE {s:.3f}, z={d/s:.1f})")
