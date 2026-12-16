
import torch, math, itertools
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import convert_hex_coord

# (1) issue の例
r = 1/3
p = torch.tensor([1.4999, 0.2887])
print("(1) issue例 (1.4999, 0.2887), r=1/3 ->", convert_hex_coord(p, "euclid2offset", hex_radius=r).tolist(),
      " / center(3,0) =", [round(v, 4) for v in convert_hex_coord(torch.tensor([3, 0]), "offset2euclid", hex_radius=r).tolist()])

# (2) 中心点の往復 offset -> euclid -> offset（docstring が想定する使い方）
offs = torch.tensor(list(itertools.product(range(-15, 16), range(-15, 16))), dtype=torch.int32)
for prec in ["single", "double"]:
    for isd in [200.0, 500.0, 1732.0508, 5000.0, 1.0, 1/3*math.sqrt(3)]:
        rad = isd / math.sqrt(3.0)
        e = convert_hex_coord(offs, "offset2euclid", hex_radius=rad, precision=prec).cpu()
        back = convert_hex_coord(e, "euclid2offset", hex_radius=rad, precision=prec).cpu()
        bad = (back != offs).any(-1)
        ex = offs[bad][:3].tolist()
        print(f"(2) {prec:6s} isd={isd:9.4f}: 往復不一致 {int(bad.sum())}/{len(offs)}  例={ex} -> {back[bad][:3].tolist()}")

# (3) 中心から少しずれた点（任意の点の所属セル判定として使った場合）
torch.manual_seed(0)
rad = 1.0
c = offs[torch.randint(len(offs), (2000,))]
e = convert_hex_coord(c, "offset2euclid", hex_radius=rad, precision="double").cpu()
for eps in [1e-6, 0.01, 0.1, 0.4]:
    ang = torch.rand(len(c), dtype=torch.float64) * 2 * math.pi
    q = e + eps * rad * torch.stack([ang.cos(), ang.sin()], -1)
    back = convert_hex_coord(q, "euclid2offset", hex_radius=rad, precision="double").cpu()
    print(f"(3) 中心から {eps:5}*r ずらした点: 元のセルと不一致 {int((back != c).any(-1).sum())}/{len(c)}")


from sionna.sys import HexGrid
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
