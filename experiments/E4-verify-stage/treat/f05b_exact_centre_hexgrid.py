"""Finding 5 (supplement): contract-conforming exact-centre input through public HexGrid/Hexagon."""
import torch
import sionna.sys.topology as topo
from sionna.sys import HexGrid, convert_hex_coord
from sionna.sys.topology import Hexagon
from sionna.phy import config
print("topology from:", topo.__file__, "| default precision:", config.precision)
for off in ([-5, 1], [-3, 2], [3, 1]):
    c = convert_hex_coord(torch.tensor(off), "offset2euclid", hex_radius=1.0)   # exact centre, default precision
    h = Hexagon(1.0, coord=c, coord_type="euclid")
    g = HexGrid(cell_radius=1, num_rings=1, center_loc=c.tolist(), center_loc_type="euclid")
    print(f"offset {off}: exact centre {[round(v,4) for v in c.tolist()]} -> Hexagon offset {h.coord_offset.tolist()}, "
          f"euclid {[round(v,4) for v in h.coord_euclid.tolist()]}; HexGrid cell_loc[0] {[round(v,4) for v in g.cell_loc[0,:2].tolist()]}")
    gd = HexGrid(cell_radius=1, num_rings=1, center_loc=c.tolist(), center_loc_type="euclid", precision="double")
    print(f"    same in double precision: HexGrid cell_loc[0] {[round(v,4) for v in gd.cell_loc[0,:2].tolist()]}")
