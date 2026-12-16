
import torch
from sionna.sys import gen_hexgrid_topology
from sionna.sys.topology import set_3gpp_scenario_parameters
for sc in ["umi","uma","rma"]:
    p = set_3gpp_scenario_parameters(sc, None, None, None, None, None, None, None, None)
    print(sc, "min_bs_ut_dist, isd, bs_height, min_ut_h, max_ut_h =", [round(float(x),2) for x in p[:5]])
for sc, mn, mx in [("umi", 5.0, 8.0), ("umi", 5.0, 9.0), ("uma", 10.0, 20.0)]:
    out = gen_hexgrid_topology(2, 1, 3, sc, min_bs_ut_dist=mn, max_bs_ut_dist=mx)
    print(f"gen_hexgrid_topology({sc}, min={mn}, max={mx}): ut_loc NaN={torch.isnan(out[0]).sum().item()}/{out[0].numel()}")
