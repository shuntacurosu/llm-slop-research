import torch
from sionna.sys import HexGrid, gen_hexgrid_topology

def nan_count(ut):
    return f"NaN={torch.isnan(ut).sum().item()}/{ut.numel()}"

# issue の例: isd=500, cell_height=25, min/max_bs_ut_dist=10/20, UT 高 0..22.5
g = HexGrid(isd=500, num_rings=1, cell_height=25.)
print("issue例        :", nan_count(g(2, 3, 10., 20., 0., 22.5)[0]))
print("対照 max=None  :", nan_count(g(2, 3, 10., None, 0., 22.5)[0]))
print("対照 max=30    :", nan_count(g(2, 3, 10., 30., 0., 22.5)[0]))

# 公開 API 経由（3GPP 既定: UT 高 1.5 m）。境界は max_bs_ut_dist < bs_height - 1.5
for sc, mn, mx in [("umi", 5., 8.), ("umi", 5., 9.), ("uma", 10., 20.)]:
    out = gen_hexgrid_topology(2, 1, 3, sc, min_bs_ut_dist=mn, max_bs_ut_dist=mx)
    print(f"gen_hexgrid_topology({sc}, min={mn}, max={mx}):", nan_count(out[0]))
