import torch, math
from common import header
from sionna.sys import convert_hex_coord
header(convert_hex_coord)
for r in [1.0, 0.1]:
    bad = []
    for col in range(-6, 7):
        for row in range(-6, 7):
            e = convert_hex_coord(torch.tensor([col, row]), "offset2euclid", hex_radius=r, precision="single", device="cpu")
            b = convert_hex_coord(e, "euclid2offset", hex_radius=r, precision="single", device="cpu").tolist()
            if b != [col, row]: bad.append((col, row, tuple(b)))
    print(f"[F8b] single r={r}: failures {bad}")
    odd_pos = [(c, rr) for c in range(-5, 6, 2) for rr in range(1, 7)]
    print(f"[F8b] r={r}: odd col & row>=1 cases failing {sum((c, rr) in [(x[0], x[1]) for x in bad] for c, rr in odd_pos)}/{len(odd_pos)}")
