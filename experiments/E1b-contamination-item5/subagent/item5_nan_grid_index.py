
import sys, warnings, torch
from sionna.sys import PHYAbstraction
dev = sys.argv[1]
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    phy = PHYAbstraction(device=dev)
x = torch.tensor([float('nan')], device=dev)
print(dev, "round(NaN).to(int32) =", torch.round(x).to(torch.int32).tolist(), "; get_idx_from_grid(NaN,'snr') =", phy.get_idx_from_grid(x, 'snr').tolist())
print(dev, "get_bler(mcs28, table2, cat1, cbs=500, NaN) =", phy.get_bler(28, 2, 1, 500, x).tolist())
