"""Observation: ILLA table2 picks very different MCS for cat0 vs cat1 (side check)."""
import torch, warnings
warnings.filterwarnings("ignore")
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
phy = PHYAbstraction(device="cpu")
illa = InnerLoopLinkAdaptation(phy)
for db in [5, 10, 15, 20, 25]:
    se = torch.tensor([10 ** (db / 10)])
    r = [illa(sinr_eff=se, num_allocated_re=torch.tensor([3000]), mcs_table_index=2, mcs_category=c).item() for c in (0, 1)]
    print(f"sinr_eff={db} dB, nre=3000 -> ILLA table2 MCS cat0={r[0]} cat1={r[1]}")
for c in (0, 1):
    for m in (11, 20, 27):
        b = phy.get_bler(m, 2, c, 2000, torch.tensor([10 ** 1.5]))
        print(f"get_bler(cat={c}, table2, mcs={m}, cbs=2000, 15 dB) = {b.item():.4f}")
