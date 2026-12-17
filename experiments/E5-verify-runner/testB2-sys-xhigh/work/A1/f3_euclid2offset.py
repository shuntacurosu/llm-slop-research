"""Finding 3: euclid2offset truncates instead of rounding."""
import math
import torch
from sionna.phy import config
import sionna.sys.topology as topo
from sionna.sys import convert_hex_coord, HexGrid
from sionna.sys.topology import Hexagon

print("topology imported from:", topo.__file__, "| convert_hex_coord from", convert_hex_coord.__module__)
print("default dtype:", config.dtype, "device:", config.device)
ORIG = topo.convert_hex_coord
calls = {"patched": 0}


def patched(coord, conversion_type, hex_radius=None, precision=None, device=None):
    """Control: round before parity / before int cast in euclid2offset."""
    if conversion_type != "euclid2offset":
        return ORIG(coord, conversion_type, hex_radius=hex_radius, precision=precision, device=device)
    calls["patched"] += 1
    dtype = config.dtype if precision is None else topo.dtypes[precision]["torch"]["dtype"]
    device = config.device if device is None else device
    coord = coord.to(dtype=dtype, device=device)
    hr = hex_radius if isinstance(hex_radius, torch.Tensor) else torch.tensor(hex_radius)
    hr = hr.to(dtype=dtype, device=device)
    dist_x, dist_y = hr * 1.5, hr * math.sqrt(3.0)
    col = torch.round(coord[..., 0] / dist_x)
    row = torch.round((coord[..., 1] - (col % 2) * dist_y / 2) / dist_y)
    return torch.stack([col.to(torch.int32), row.to(torch.int32)], dim=-1)


def roundtrip_failures(radius, rng=6, precision=None):
    cols, rows = torch.meshgrid(torch.arange(-rng, rng + 1), torch.arange(-rng, rng + 1), indexing="ij")
    off = torch.stack([cols.reshape(-1), rows.reshape(-1)], -1).to(torch.int32)
    e = topo.convert_hex_coord(off, "offset2euclid", hex_radius=radius, precision=precision)
    back = topo.convert_hex_coord(e, "euclid2offset", hex_radius=radius, precision=precision)
    bad = (back != off).any(-1)
    return int(bad.sum()), off.shape[0], off[bad][:3].tolist(), back[bad][:3].tolist()


# ---- 1. reported example
r = 0.7
off = torch.tensor([1, 3], dtype=torch.int32)
e = convert_hex_coord(off, "offset2euclid", hex_radius=r)
dist_x = torch.tensor(r, dtype=torch.float32) * 1.5
dist_y = torch.tensor(r, dtype=torch.float32) * math.sqrt(3.0)
col_f = e[0] / dist_x
row_f = (e[1] - (col_f % 2) * dist_y / 2) / dist_y
print(f"\n[example] radius=0.7 offset (1,3): euclid={e.tolist()}, col_f={col_f.item():.9f}, row_f={row_f.item():.9f}")
print("[example] euclid2offset ->", convert_hex_coord(e, "euclid2offset", hex_radius=r).tolist())
print("[example] euclid2axial ->", convert_hex_coord(e, "euclid2axial", hex_radius=r).tolist(),
      "| expected axial", convert_hex_coord(off, "offset2axial").tolist())
h = Hexagon(radius=r, coord=e, coord_type="euclid")
print("[example] Hexagon(coord_type='euclid'): coord_offset", h.coord_offset.tolist(),
      "coord_euclid", h.coord_euclid.tolist(), "(input", e.tolist(), ")")
g = HexGrid(num_rings=1, cell_radius=r, center_loc=e.tolist(), center_loc_type="euclid")
print("[example] HexGrid(center_loc_type='euclid', center_loc=euclid(1,3)): cell_loc[0] =",
      g.cell_loc[0, :2].tolist(), " (requested", e.tolist(), ")")

# ---- 2. sweeps (13x13 offsets = 169 per radius)
print("\n[sweep] float32, offsets col,row in [-6,6]")
radius_sets = {
    "reported-like small radii [0.3,0.7,1.1,1.7,2.3,3.1]": [0.3, 0.7, 1.1, 1.7, 2.3, 3.1],
    "isd-derived R=isd/sqrt3 for isd in [200,500,5000,20,50,100]": [i / math.sqrt(3) for i in (200, 500, 5000, 20, 50, 100)],
    "integer radii [1,2,5,10,25,100]": [1, 2, 5, 10, 25, 100],
}
for name, radii in radius_sets.items():
    tot = 0
    for rr in radii:
        nb, n, ex_in, ex_out = roundtrip_failures(rr)
        tot += nb
    print(f"  {name}: failures {tot}/{6*169}")
for rr in [0.7, 115.47005383792516, 288.6751345948129]:
    for prec in ("single", "double"):
        nb, n, ex_in, ex_out = roundtrip_failures(rr, precision=prec)
        print(f"  radius={rr:.4f} {prec}: failures {nb}/{n}; examples in {ex_in} -> out {ex_out}")

# random radii: rate estimate
g_ = torch.Generator().manual_seed(0)
radii = (torch.rand(200, generator=g_) * 300 + 0.1).tolist()
fails = sum(roundtrip_failures(rr)[0] for rr in radii)
print(f"  200 random radii U(0.1,300.1) seed 0 float32: failures {fails}/{200*169} = {fails/(200*169):.4f}")

# ---- 3. control: patched convert_hex_coord
topo.convert_hex_coord = patched
try:
    print("\n[control] patched euclid2offset (round):")
    print("  example ->", topo.convert_hex_coord(e, "euclid2offset", hex_radius=r).tolist())
    h2 = Hexagon(radius=r, coord=e, coord_type="euclid")
    print("  Hexagon coord_offset", h2.coord_offset.tolist())
    g2 = HexGrid(num_rings=1, cell_radius=r, center_loc=e.tolist(), center_loc_type="euclid")
    print("  HexGrid cell_loc[0]", g2.cell_loc[0, :2].tolist())
    for name, radii_ in radius_sets.items():
        tot = sum(roundtrip_failures(rr)[0] for rr in radii_)
        print(f"  {name}: failures {tot}/{6*169}")
    fails = sum(roundtrip_failures(rr)[0] for rr in radii)
    print(f"  200 random radii: failures {fails}/{200*169}")
    print("  patched function was called", calls["patched"], "times")
finally:
    topo.convert_hex_coord = ORIG
