"""C1 #8 aux: lowest available MCS for table 1 / category 0 at very low SINR."""
import torch, sionna
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
print("sionna from:", sionna.__file__)
phy = PHYAbstraction(device="cpu")
illa = InnerLoopLinkAdaptation(phy, bler_target=0.1, device="cpu")
for s in [0.0, 1e-30, 0.1, 1.0]:
    mcs, low = illa(sinr_eff=torch.full([2], s), num_allocated_re=torch.full([2], 1000),
                    return_lowest_available_mcs=True)
    print(f"sinr_eff={s:g}: mcs={mcs.tolist()} lowest_available={low.tolist()}")
