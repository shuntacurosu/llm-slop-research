"""Issue 2: drop_uts_in_sector treats min_bs_ut_dist as a 3D distance when
bs_height/ut_height are given, while set_3gpp_scenario_parameters now
documents its min_bs_ut_dist output as 2D."""
import math

import torch

import sionna
import sionna.phy.channel.utils as cu
from sionna.phy import config
from sionna.phy.channel import drop_uts_in_sector, set_3gpp_scenario_parameters

print("sionna from:", sionna.__file__)
config.seed = 42

p = set_3gpp_scenario_parameters("uma", device="cpu")
min_d, isd, bs_h, min_uth, max_uth = [x.item() for x in p[:5]]
print(f"uma defaults: min_bs_ut_dist={min_d} isd={isd} bs_height={bs_h} "
      f"ut_height=[{min_uth},{max_uth}]")

N = (50, 4000)
for tag, kw in [
    ("with heights (bs=25, ut=1.5)", dict(bs_height=bs_h, ut_height=min_uth)),
    ("CONTROL no heights (defaults 0, 0)", dict()),
]:
    xy = drop_uts_in_sector(*N, p[0], p[1], precision="double", device="cpu",
                            **kw)
    d2 = torch.linalg.vector_norm(xy, dim=-1)
    dz = kw.get("bs_height", 0.0) - kw.get("ut_height", 0.0)
    d3 = torch.sqrt(d2**2 + dz**2)
    print(f"[{tag}] N={d2.numel()}")
    print(f"    2D dist min={d2.min().item():.4f}, "
          f"frac 2D < {min_d}: {(d2 < min_d - 1e-9).double().mean().item():.4%}")
    print(f"    3D dist min={d3.min().item():.4f}")

print("expected 2D min if treated as 3D: sqrt(35^2-23.5^2) =",
      round(math.sqrt(35**2 - 23.5**2), 4))

# Does the same value go through drop_uts_in_sector with heights on any
# library path?  generate_uts_topology passes no heights:
import inspect
src = inspect.getsource(cu.generate_uts_topology)
call = src[src.index("drop_uts_in_sector("):]
call = call[:call.index(")") + 1]
print("generate_uts_topology call:\n", call)
