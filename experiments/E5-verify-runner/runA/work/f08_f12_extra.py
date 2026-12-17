"""Extra checks for #8 (which cells fail; rounded user input) and #12 (NaN reachability with min<=max)."""
import math
import torch
from sionna.phy import config
from sionna.sys import HexGrid, convert_hex_coord
config.device = "cpu"
config.seed = 3
for prec in ("single",):
    fails = []
    for col in range(-6, 7):
        for row in range(-6, 7):
            e = convert_hex_coord(torch.tensor([col, row]), "offset2euclid", hex_radius=1.0, precision=prec)
            b = convert_hex_coord(e, "euclid2offset", hex_radius=1.0, precision=prec).tolist()
            if b != [col, row]:
                fails.append((col, row))
    print("#8 single R=1 failing (col,row):", fails)
    odd_pos = [(c, r) for c in range(-6, 7) for r in range(1, 7) if c % 2]
    print("   odd col & row>=1 cells:", len(odd_pos), " of which failing:", sum((c, r) in fails for (c, r) in odd_pos))
# user-typed centres rounded to 3 decimals (R=100 m, isd 173.2 m) e.g. "(150.0, 259.808)"
R = 100.0
tot = bad = 0
for col in range(-4, 5):
    for row in range(-4, 5):
        e = convert_hex_coord(torch.tensor([col, row]), "offset2euclid", hex_radius=R, precision="double")
        typed = torch.round(e * 1000) / 1000
        for prec in ("single", "double"):
            b = convert_hex_coord(typed, "euclid2offset", hex_radius=R, precision=prec).tolist()
            tot += 1
            bad += b != [col, row]
print(f"#8 centres typed with 3 decimals (R=100): wrong offset in {bad}/{tot} conversions (single+double)")
# #12 NaN with min <= max
grid = HexGrid(num_rings=1, isd=500.0, cell_height=25.0, precision="double")
ut, mir, wd = grid(10, 5, min_bs_ut_dist=10.0, max_bs_ut_dist=20.0, min_ut_height=1.5, max_ut_height=22.5)
print("#12 min=10, max=20, h_ut in [1.5,22.5], h_bs=25: NaN fraction in ut_loc:", torch.isnan(ut).any(-1).double().mean().item(),
      " NaN in wraparound_dist:", torch.isnan(wd).any().item())
