
import torch
import sionna
from sionna.phy import config
from sionna.sys import HexGrid, convert_hex_coord
print("sionna from:", sionna.__file__)
isd = 200.0; rad = isd / 3 ** 0.5
outs = {}
for name, kw in [("offset (1,1)", dict(center_loc=(1, 1), center_loc_type="offset")),
                 ("euclid center of (1,2)", dict(center_loc=convert_hex_coord(torch.tensor([1, 2]), "offset2euclid", hex_radius=rad, precision="double").cpu().tolist(), center_loc_type="euclid")),
                 ("offset (1,2) [intended]", dict(center_loc=(1, 2), center_loc_type="offset"))]:
    g = HexGrid(isd=isd, num_rings=1, precision="double", device="cpu", **kw)
    config.seed = 7
    ut, mirror, wd = g(4, 5, 10.0, None, 1.5, 1.5)
    outs[name] = (g.grid[0].coord_offset.tolist(), ut, wd)
    print(f"{name:26s}: grid center offset={g.grid[0].coord_offset.tolist()}")
a, b, c = outs["euclid center of (1,2)"], outs["offset (1,2) [intended]"], outs["offset (1,1)"]
print("euclid-path vs intended: wraparound_dist equal:", torch.allclose(a[2], b[2]), " ut_loc shift (unique):", torch.unique((a[1] - b[1]).round(decimals=6).reshape(-1, 3), dim=0).tolist()[:3])
print("euclid-path vs offset(1,1): wraparound_dist equal:", torch.allclose(a[2], c[2]), " ut_loc equal:", torch.allclose(a[1], c[1]))
