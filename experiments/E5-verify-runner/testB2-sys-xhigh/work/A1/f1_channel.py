"""Finding 1: follow bs_virtual_loc into the channel model (UMiScenario.distance_2d / basic_pathloss).

Compares three wrap-vector sets on the same seeded UT drop:
  orig : code as is
  A    : 19-site table unrotated / 7-site table rotated (reviewer's fix), = tiling chirality A
  B    : mirror chirality (also a valid tiling)
"""
import math
import os
import numpy as np
import torch
from sionna.phy import config
import sionna.sys.topology as topo
from sionna.sys import gen_tr38901_multicell_topology
from sionna.phy.channel.tr38901 import UMiScenario, PanelArray

print("topology imported from:", topo.__file__)

S3 = math.sqrt(3.0)
ORIG = topo._tr38901_wrap_vectors


def rot60(qr):
    return (-qr[1], qr[0] + qr[1])


def chirality_vectors(t1):
    def fn(num_rings, isd, dtype, device):
        if num_rings == 0:
            return torch.zeros((1, 2), dtype=dtype, device=device)
        t = t1(num_rings)
        out = [(0, 0)]
        cur = t
        for _ in range(6):
            out.append(cur)
            cur = rot60(cur)
        a1 = torch.tensor([isd, 0.0], dtype=torch.float64)
        a2 = torch.tensor([isd / 2, isd * S3 / 2], dtype=torch.float64)
        v = torch.stack([q * a1 + r * a2 for q, r in out])
        return v.to(dtype=dtype, device=device)
    return fn


FIX_A = chirality_vectors(lambda n: (n + 1, n))
FIX_B = chirality_vectors(lambda n: (n, n + 1))

fc = 3.5e9
arr = dict(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
           polarization_type="V", antenna_pattern="omni", carrier_frequency=fc)


def run(nr, fn, seed=7):
    topo._tr38901_wrap_vectors = fn
    try:
        config.seed = seed
        t = gen_tr38901_multicell_topology("umi", batch_size=2, num_ut_per_sector=10,
                                           carrier_frequency=fc, num_rings=nr)
    finally:
        topo._tr38901_wrap_vectors = ORIG
    sc = UMiScenario(fc, "low", PanelArray(**arr), PanelArray(**arr), "downlink")
    config.seed = seed
    sc.set_topology(t[0], t[1], t[2], t[3], t[4], t[5], los=None,
                    bs_virtual_loc=t[7], bs_site_ids=t[8], distance_2d_in=t[10])
    return t, sc


for nr in (1, 2):
    print(f"\n=== num_rings={nr} (default UMi isd=200) ===")
    res = {k: run(nr, f) for k, f in (("orig", ORIG), ("A", FIX_A), ("B", FIX_B))}
    print("orig wrap fn restored:", topo._tr38901_wrap_vectors is ORIG)
    print("same ut_loc across runs:",
          all(torch.equal(res["orig"][0][0], res[k][0][0]) for k in ("A", "B")))
    d = {k: res[k][1].distance_2d.double() for k in res}  # [B, num_bs, num_ut]
    pl = {k: res[k][1].basic_pathloss.double() for k in res}
    for k in ("A", "B"):
        diff = (d["orig"] - d[k]).abs()
        print(f"distance_2d orig vs {k}: links differing >1 m: {(diff > 1).double().mean():.3f}, "
              f"max {diff.max():.1f} m; orig shorter than {k} by >1 m: {((d[k]-d['orig']) > 1).double().mean():.3f}")
        # nearest-site (min distance_2d) per UT, by site (3 sectors share a site)
        near_o = d["orig"].argmin(dim=1) // 3
        near_k = d[k].argmin(dim=1) // 3
        print(f"  nearest site per UT differs orig vs {k}: {(near_o != near_k).double().mean():.3f}")
    # A vs B (two valid tilings) for reference
    diff_ab = (d["A"] - d["B"]).abs()
    print(f"distance_2d A vs B (two valid tilings): links differing >1 m: {(diff_ab > 1).double().mean():.3f}")
    near_a = d["A"].argmin(dim=1) // 3
    near_b = d["B"].argmin(dim=1) // 3
    print(f"  nearest site per UT differs A vs B: {(near_a != near_b).double().mean():.3f}")
    # min distance to any BS: orig can place a phantom BS closer than every true image
    mind = {k: d[k].min(dim=1).values for k in d}
    print("UTs whose min BS 2D distance under orig < min(A,B) - 1 m:",
          float(((mind["orig"] < torch.minimum(mind["A"], mind["B"]) - 1)).double().mean()))
    print("basic_pathloss shape", tuple(pl["orig"].shape),
          "| mean |PL_orig-PL_A| over links:", float((pl["orig"] - pl["A"]).abs().mean()), "dB")
