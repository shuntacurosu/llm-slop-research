import torch
from common import header
from sionna.sys import HexGrid
from sionna.phy import config
header(HexGrid)
config.seed = 3
g = HexGrid(num_rings=1, isd=500.0, cell_height=25.0, device="cpu", precision="double")
ut, mirror, dist = g(batch_size=50, num_ut_per_sector=5, min_bs_ut_dist=10.0, max_bs_ut_dist=20.0, min_ut_height=1.5, max_ut_height=22.5)
print("[F12b] min=10 max=20: NaN in ut_loc x/y: %.1f%%, z NaN: %.1f%%, wraparound_dist NaN: %.1f%%" % (
    torch.isnan(ut[..., :2]).any(-1).float().mean() * 100, torch.isnan(ut[..., 2]).float().mean() * 100, torch.isnan(dist).float().mean() * 100))
# control: patch check -> raises instead
import sionna.sys.topology as tp
src = open(tp.__file__, encoding="utf-8").read()
print("[F12b] existing checks present: min<=max:", "min_bs_ut_dist must not exceed max_bs_ut_dist" in src, "; r_max2>=r_min2 check present:", "r_max2 >= r_min2" in src)
