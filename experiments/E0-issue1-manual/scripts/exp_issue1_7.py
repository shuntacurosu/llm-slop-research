
import inspect, torch
from sionna.sys import HexGrid
import sionna.sys.topology as T
print("gen_hexgrid_topology sig:", inspect.signature(T.gen_hexgrid_topology))
torch.manual_seed(0)

def drop(cell_height, min_d, max_d, min_h, max_h, isd=500):
    g = HexGrid(isd=isd, num_rings=1, cell_height=cell_height)
    try:
        out = g(2, 3, min_d, max_d, min_h, max_h)
        ut = out[0]
        return f"ut_loc shape={tuple(ut.shape)} NaN={torch.isnan(ut).sum().item()}/{ut.numel()}"
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:90]}"

print("(1) issue例 isd=500 h_bs=25 min/max=10/20 ut_h=0..22.5 :", drop(25., 10., 20., 0., 22.5))
print("(2) 同上 max_ut_height=0（UT 地上）                  :", drop(25., 10., 20., 0., 0.))
print("(3) 対照 max=None（既定=セル半径）                     :", drop(25., 10., None, 0., 22.5))
print("(4) 対照 max=30 (>25)                                 :", drop(25., 10., 30., 0., 22.5))
# (5) 現実的なパラメータでの境界: UMi 既定 (h_bs=10, UT 1.5..22.5) で max_bs_ut_dist を小さく
for m in [25., 15., 12., 10.]:
    print(f"(5) h_bs=10, UT 1.5..22.5, min=10, max={m:5}       :", drop(10., 10., m, 1.5, 22.5, isd=200))
