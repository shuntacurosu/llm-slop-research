
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

from sionna.sys import PHYAbstraction

for dev in DEVICES:
    print("\n==== device", dev, "====")
    phy = PHYAbstraction(device=dev)
    g = torch.Generator().manual_seed(0)
    sinr = (10 ** ((torch.rand(1, 2, 8, 2, 1, generator=g) * 30) / 10)).to(dev)
    mcs = torch.tensor([[28, 27]], device=dev)
    for cat in (0, 1):
        try:
            out = phy(mcs, sinr=sinr, mcs_table_index=2, mcs_category=cat)
            print(f"cat={cat} default check: no exception; sinr_eff={out[2].tolist()}")
        except Exception as e:
            print(f"cat={cat} default (check_mcs_index_validity=True): {type(e).__name__}: {e}")
        out = phy(mcs, sinr=sinr, mcs_table_index=2, mcs_category=cat, check_mcs_index_validity=False)
        nd, harq, se, tbler, bler = out
        print(f"cat={cat} check_mcs_index_validity=False: users (mcs)=[28,27]")
        print(f"   num_decoded_bits={nd.tolist()} harq={harq.tolist()} sinr_eff={se.tolist()} tbler={tbler.tolist()} bler={bler.tolist()}")
