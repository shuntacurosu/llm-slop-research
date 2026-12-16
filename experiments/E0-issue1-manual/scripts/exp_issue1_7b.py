
import torch
from sionna.sys import gen_hexgrid_topology
for m in [None, 12.0]:
    try:
        out = gen_hexgrid_topology(2, 1, 3, "umi", min_bs_ut_dist=10.0, max_bs_ut_dist=m)
        ut_loc = out[0]
        print(f"gen_hexgrid_topology(umi, max_bs_ut_dist={m}): ut_loc NaN={torch.isnan(ut_loc).sum().item()}/{ut_loc.numel()}; "
              f"any NaN in outputs: {[torch.isnan(x).any().item() if torch.is_tensor(x) and x.is_floating_point() else None for x in out]}")
    except Exception as e:
        print(f"gen_hexgrid_topology(umi, max_bs_ut_dist={m}) raised {type(e).__name__}: {str(e)[:100]}")
