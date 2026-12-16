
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
    print(f"(3) 中心から {eps:5}·r ずらした点: 元のセルと不一致 {int((back != c).any(-1).sum())}/{len(c)}")
