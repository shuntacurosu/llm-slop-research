
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import math, sionna
from sionna.sys import convert_hex_coord
from sionna.sys.topology import HexGrid
# (1) Where do round-trip failures occur? small offsets only, float32 (default precision)
for lim in (3, 5, 10):
    offs = torch.stack(torch.meshgrid(torch.arange(-lim, lim+1), torch.arange(-lim, lim+1), indexing="ij"), -1).reshape(-1, 2)
    bad = tot = 0; neg = 0
    for rad in [1/3, 0.1, 1.0, 7.0, 10.0, 200/math.sqrt(3), 500/math.sqrt(3), 5000/math.sqrt(3)]:
        e = convert_hex_coord(offs, "offset2euclid", hex_radius=rad, precision="single", device="cpu")
        back = convert_hex_coord(e, "euclid2offset", hex_radius=rad, precision="single", device="cpu")
        mm = (back != offs).any(-1); bad += int(mm.sum()); tot += mm.numel()
        neg += int((mm & (offs < 0).any(-1)).sum())
    print(f"float32 round trip, |offset|<={lim}, 8 radii: mismatches {bad}/{tot} ({100*bad/tot:.2f}%), of which involve a negative coordinate: {neg}")
# (2) Arbitrary points (snap-to-grid use in Hexagon.coord_euclid): trunc vs nearest center
g = torch.Generator().manual_seed(0)
r = 1.0
pts = (torch.rand(20000, 2, generator=g, dtype=torch.float64) - 0.5) * 30
res = convert_hex_coord(pts, "euclid2offset", hex_radius=r, precision="double", device="cpu")
offs = torch.stack(torch.meshgrid(torch.arange(-15, 16), torch.arange(-15, 16), indexing="ij"), -1).reshape(-1, 2)
cent = convert_hex_coord(offs, "offset2euclid", hex_radius=r, precision="double", device="cpu")
near = offs[torch.cdist(pts, cent).argmin(dim=1)]
print(f"arbitrary points in [-15,15]^2 (r=1): euclid2offset != nearest hexagon for {float((res != near).any(-1).float().mean())*100:.1f}% of points")
# (3) HexGrid(center_loc_type='euclid') with an exact center: final use (relative geometry)
rad = 1.0
c = convert_hex_coord(torch.tensor([1, 2]), "offset2euclid", hex_radius=rad, precision="single", device="cpu")
ga = HexGrid(num_rings=1, cell_radius=rad, center_loc=(1, 2), center_loc_type="offset", device="cpu")
gb = HexGrid(num_rings=1, cell_radius=rad, center_loc=c.tolist(), center_loc_type="euclid", device="cpu")
print(f"HexGrid offset (1,2) center cell_loc[0] = {ga.cell_loc[0].tolist()}; HexGrid euclid {c.tolist()} -> center offset {gb.grid[0].coord_offset.tolist()} cell_loc[0] = {gb.cell_loc[0].tolist()}")
sionna.phy.config.seed = 3; ua, ma, wa = ga(2, 4, 0.1)
sionna.phy.config.seed = 3; ub, mb, wb = gb(2, 4, 0.1)
print(f"   same seed: ut_loc shift = {(ub - ua)[0,0,0,0].tolist()} (constant: {bool(torch.allclose(ub - ua, (ub - ua)[0,0,0,0].expand_as(ub), atol=1e-4))}); wraparound_dist equal: {bool(torch.allclose(wa, wb, atol=1e-4))}")
