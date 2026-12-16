"""Finding 8: list round-trip failures for exact centres (float32)."""
import torch
from sionna.phy import config
from sionna.sys import convert_hex_coord
config.device = "cpu"
for radius in (1.0, 0.1):
    offs = torch.tensor([[c, r] for c in range(-6, 7) for r in range(-6, 7)])
    eu = convert_hex_coord(offs, "offset2euclid", hex_radius=radius)
    back = convert_hex_coord(eu, "euclid2offset", hex_radius=radius)
    bad = (back != offs).any(-1)
    print(f"radius {radius}: failing offsets:", offs[bad].tolist())
    odd_pos = [(c, r) for c, r in offs.tolist() if c % 2 == 1 and c > 0 and r >= 1]
    print(f"   odd positive col & row>=1: {len(odd_pos)} cases, failing among them:",
          sum(1 for (c, r) in odd_pos if bad[(offs == torch.tensor([c, r])).all(-1)].item()))
