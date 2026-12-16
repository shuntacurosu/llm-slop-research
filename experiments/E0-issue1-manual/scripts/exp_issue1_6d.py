
import torch, math, itertools
from sionna.sys import HexGrid, convert_hex_coord
for prec in ["single", "double"]:
    for isd in [200.0, 500.0]:
        rad = isd / math.sqrt(3)
        bad, tot, ex = 0, 0, None
        for off in itertools.product(range(-4, 5), range(-4, 5)):
            e = convert_hex_coord(torch.tensor(off), "offset2euclid", hex_radius=rad, precision=prec).cpu().tolist()
            g = HexGrid(isd=isd, num_rings=1, center_loc=e, center_loc_type="euclid", precision=prec)
            got = tuple(g.grid[0].coord_offset.cpu().tolist())
            tot += 1
            if got != off:
                bad += 1; ex = ex or (off, [round(v, 3) for v in e], got)
        print(f"HexGrid(center_loc=正確なセル中心, euclid) {prec:6s} isd={isd}: 別セルに配置 {bad}/{tot}  例: offset {ex[0]} の中心 {ex[1]} -> {ex[2]}" if ex else f"{prec} isd={isd}: 0/{tot}")
# 任意の点（例: 原点からわずかにずれた点）
for p in [(0.0, 0.0), (-0.001, 0.0), (0.0, -0.001), (10.0, 10.0), (-10.0, -10.0)]:
    g = HexGrid(isd=500.0, num_rings=1, center_loc=p, center_loc_type="euclid")
    print(f"HexGrid(center_loc={p}, euclid, isd=500): 中心セル offset={g.grid[0].coord_offset.cpu().tolist()} euclid={[round(v,2) for v in g.grid[0].coord_euclid.cpu().tolist()]}")
