
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import math
from sionna.sys import convert_hex_coord
from sionna.sys.topology import Hexagon, HexGrid
r = 1/3
p = torch.tensor([1.4999, 0.2887], dtype=torch.float64)
out = convert_hex_coord(p, "euclid2offset", hex_radius=r, precision="double", device="cpu")
offs = torch.stack(torch.meshgrid(torch.arange(-6, 7), torch.arange(-6, 7), indexing="ij"), -1).reshape(-1, 2)
cent = convert_hex_coord(offs, "offset2euclid", hex_radius=r, precision="double", device="cpu")
dd = (cent - p).norm(dim=-1); j = int(dd.argmin())
print(f"claim example p={p.tolist()}, r=1/3: euclid2offset -> {out.tolist()}; nearest center offset = {offs[j].tolist()} (dist {float(dd[j]):.2e}); dist to center of returned offset = {float((convert_hex_coord(out, 'offset2euclid', hex_radius=r, precision='double', device='cpu') - p).norm()):.4f}")
print(f"   hex radius r = {r:.4f}; the point is {float(dd[j]):.2e} from a center (relative {float(dd[j])/r:.1e} r) -> not an exact center")
# truncation vs rounding (cause): control with rounding of col and parity from rounded col
def fixed_e2o(c, rad):
    dx, dy = rad*1.5, rad*math.sqrt(3)
    col = torch.round(c[...,0]/dx); row = torch.round((c[...,1] - (col % 2)*dy/2)/dy)
    return torch.stack([col, row], -1).to(torch.int32)
print("   [control: round instead of trunc] ->", fixed_e2o(p, r).tolist())

# Round trip on exact computed centers (in-contract input)
for prec in ("single", "double"):
    for dev in DEVICES:
        bad = 0; tot = 0; ex = []
        offs = torch.stack(torch.meshgrid(torch.arange(-40, 41), torch.arange(-40, 41), indexing="ij"), -1).reshape(-1, 2)
        for rad in [1/3, 0.1, 1.0, 7.0, 10.0, 35.0/math.sqrt(3), 200/math.sqrt(3), 500/math.sqrt(3), 5000/math.sqrt(3), 288.675]:
            e = convert_hex_coord(offs, "offset2euclid", hex_radius=rad, precision=prec, device=dev)
            back = convert_hex_coord(e, "euclid2offset", hex_radius=rad, precision=prec, device=dev).cpu()
            m = (back != offs).any(-1)
            bad += int(m.sum()); tot += m.numel()
            if m.any() and len(ex) < 3:
                k = int(m.nonzero()[0]); ex.append((round(rad,4), offs[k].tolist(), back[k].tolist()))
        print(f"round trip offset->euclid->offset [{prec}, {dev}]: mismatches {bad}/{tot}; examples (radius, offset, returned) = {ex}")

# Public consumers: Hexagon(coord_type='euclid') and HexGrid(center_loc_type='euclid')
h = Hexagon(radius=r, coord=[1.4999, 0.2887], coord_type="euclid", precision="double", device="cpu")
print(f"Hexagon(coord=[1.4999,0.2887], euclid): coord_offset={h.coord_offset.tolist()} coord_euclid={[round(x,4) for x in h.coord_euclid.tolist()]}")
for prec in ("single", "double"):
    bad = []
    for rad in [1.0, 10.0, 500/math.sqrt(3)]:
        for o in [(1, 2), (3, 0), (-3, 1), (5, -4), (-7, -7), (11, 6)]:
            c = convert_hex_coord(torch.tensor(o), "offset2euclid", hex_radius=rad, precision=prec, device="cpu")
            g = HexGrid(num_rings=1, cell_radius=rad, center_loc=c.tolist(), center_loc_type="euclid", precision=prec, device="cpu")
            if g.grid[0].coord_offset.tolist() != list(o):
                bad.append((rad, o, g.grid[0].coord_offset.tolist()))
    print(f"HexGrid(center_loc_type='euclid', center = exact computed center) [{prec}]: mismatches = {bad}")
