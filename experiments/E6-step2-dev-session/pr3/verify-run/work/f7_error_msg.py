# Finding 7: ValueError in gen_hexgrid_topology without max_bs_ut_dist
import torch
import sionna.sys.topology as topo_mod
print("topology module:", topo_mod.__file__)
from sionna.phy import config
config.seed = 1
for kw in [dict(scenario="uma", isd=40.0), dict(scenario="uma", isd=40.0, min_bs_ut_dist=0.0),
           dict(scenario="uma", isd=47.0, min_bs_ut_dist=0.0), dict(scenario="uma")]:
    try:
        out = topo_mod.gen_hexgrid_topology(batch_size=2, num_rings=1, num_ut_per_sector=5,
                                            precision="double", device="cpu", **kw)
        ut = out[0]
        print(kw, "-> OK; ut_loc finite:", bool(torch.isfinite(ut).all()),
              "NaN count:", int(torch.isnan(ut).sum()))
    except Exception as e:
        print(kw, "->", type(e).__name__, ":", e)
