"""Issue 1: drop_uts_in_sector places UTs outside the hexagon when
min_bs_ut_dist > isd / 2 (no check before _sample_hexagon_half_sector)."""
import math
import sys

import torch

import sionna
import sionna.phy.channel.utils as cu
from sionna._validation import check_tensor
from sionna.phy import config
from sionna.phy.channel import (
    drop_uts_in_sector,
    gen_single_sector_topology,
    gen_single_sector_topology_interferers,
)

print("sionna from:", sionna.__file__)
print("utils from:", cu.__file__)
config.seed = 1234
DEV = "cpu"


def hex_excess(xy, apothem):
    """Max over the 6 edge normals (at 30 + 60k deg) of the projection minus
    the apothem. > 0 means outside the hexagon centered at the origin."""
    ang = torch.tensor([math.radians(30 + 60 * k) for k in range(6)],
                       dtype=xy.dtype)
    n = torch.stack([torch.cos(ang), torch.sin(ang)], -1)  # [6,2]
    proj = xy @ n.T  # [...,6]
    return proj.max(-1).values - apothem


def report(tag, xy, isd, min_d):
    xy = xy.to(torch.float64)
    apothem = isd / 2
    radius = isd / math.sqrt(3)
    d = torch.linalg.vector_norm(xy, dim=-1)
    ex = hex_excess(xy, apothem)
    n = xy.numel() // 2
    print(f"[{tag}] isd={isd} apothem={apothem:.4f} radius={radius:.4f} "
          f"min_d={min_d}  N={n}")
    print(f"    dist: min={d.min().item():.4f} max={d.max().item():.4f}")
    print(f"    outside hexagon (excess>1e-6): {(ex > 1e-6).sum().item()} "
          f"({(ex > 1e-6).double().mean().item()*100:.2f}%), "
          f"max excess={ex.max().item():.4f} m")
    print(f"    dist < min_d - 1e-6: {(d < min_d - 1e-6).sum().item()}")
    print(f"    dist > radius + 1e-6: {(d > radius + 1e-6).sum().item()}")


# 1) Reported example: min 60 > radius 57.735
xy = drop_uts_in_sector(2, 2000, 60.0, 100.0, precision="double", device=DEV)
report("reported drop_uts_in_sector(2,2000,60,100)", xy, 100.0, 60.0)

# 2) Satisfiable range apothem < min <= radius (corners of the hexagon exist)
for min_d in [50.0, 50.5, 52.0, 55.0, 57.7]:
    xy = drop_uts_in_sector(2, 2000, min_d, 100.0, precision="double",
                            device=DEV)
    report(f"drop_uts_in_sector min={min_d}", xy, 100.0, min_d)

# 3) Same in single precision (default)
xy = drop_uts_in_sector(2, 2000, 60.0, 100.0, device=DEV)
report("float32 reported example", xy, 100.0, 60.0)

# 4) Public, higher-level paths
ut_loc, bs_loc, *_ = gen_single_sector_topology(
    2, 2000, "uma", min_bs_ut_dist=60.0, isd=100.0, precision="double",
    device=DEV)
report("gen_single_sector_topology(uma, min=60, isd=100)", ut_loc[..., :2],
       100.0, 60.0)
ut_loc, bs_loc, *_ = gen_single_sector_topology(
    2, 2000, "uma", min_bs_ut_dist=55.0, isd=100.0, precision="double",
    device=DEV)
report("gen_single_sector_topology(uma, min=55, isd=100)", ut_loc[..., :2],
       100.0, 55.0)
out = gen_single_sector_topology_interferers(
    2, 500, 500, "uma", min_bs_ut_dist=60.0, isd=100.0, precision="double",
    device=DEV)
ut_loc = out[0]
print("interferers: ut_loc shape", tuple(ut_loc.shape))
report("gen_single_sector_topology_interferers served (first 500)",
       ut_loc[:, :500, :2], 100.0, 60.0)

# 5) Default scenario values never reach the condition
for sc in ["umi", "uma", "rma", "umi-calibration", "uma-calibration"]:
    p = cu.set_3gpp_scenario_parameters(sc, device=DEV)
    print(f"default {sc}: min={p[0].item()} isd/2={p[1].item()/2} "
          f"-> min<=isd/2: {p[0].item() <= p[1].item()/2}")

# 6) Control: add the check HexGrid has (r_min2 <= apothem**2) -> raises
orig = cu._sample_hexagon_half_sector
calls = {"n": 0}


def checked(shape, apothem, r_min2, r_max2=None, **kw):
    calls["n"] += 1
    check_tensor(  # same helper as HexGrid
        torch.all(torch.as_tensor(r_min2) <= apothem.to(torch.float64) ** 2
                  + 0.0),
        "The minimum BS-UT distance cannot be larger than half the "
        "inter-site distance")
    return orig(shape, apothem, r_min2, r_max2, **kw)


cu._sample_hexagon_half_sector = checked
try:
    for min_d in [35.0, 50.0]:
        xy = drop_uts_in_sector(2, 2000, min_d, 100.0, precision="double",
                                device=DEV)
        report(f"CONTROL(patched) min={min_d}", xy, 100.0, min_d)
    try:
        drop_uts_in_sector(2, 2000, 60.0, 100.0, precision="double",
                           device=DEV)
        print("CONTROL min=60: no exception (unexpected)")
    except Exception as e:  # noqa: BLE001
        print(f"CONTROL min=60: {type(e).__name__}: {e}")
    print("patched sampler calls:", calls["n"])
finally:
    cu._sample_hexagon_half_sector = orig
