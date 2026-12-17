"""Finding 3: natural example via HexGrid(isd=...) with an exact Euclidean centre."""
import math, torch
import sionna.sys.topology as topo
from sionna.sys import HexGrid, convert_hex_coord
print("topology imported from:", topo.__file__)
isd = 10 * math.sqrt(3)
R = torch.tensor(isd, dtype=torch.float32) / math.sqrt(3.0)
print("R from isd (float32):", repr(R.item()))
exact = convert_hex_coord(torch.tensor([2, 0]), "offset2euclid", hex_radius=10.0)
print("exact centre of offset (2,0) at R=10:", exact.tolist(), "| x/dist_x =", (exact[0] / (R * 1.5)).item())
g = HexGrid(num_rings=1, isd=isd, center_loc=exact.tolist(), center_loc_type="euclid")
print("HexGrid(isd=10*sqrt3, center_loc=(30,0), euclid): grid[0].coord_offset", g.grid[0].coord_offset.tolist(),
      "cell_loc[0]", [round(v, 3) for v in g.cell_loc[0, :2].tolist()])
