
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

from sionna.sys import EESM

for dev in DEVICES:
    print("\n==== device", dev, "====")
    eesm = EESM(device=dev)
    bt = eesm.beta_tensor
    print("beta_tensor shape", tuple(bt.shape))
    print("len(beta_table['index'][1]) =", len(eesm.beta_table['index'][1]), " len(beta_table['index'][2]) =", len(eesm.beta_table['index'][2]))
    print("beta_tensor[0,26:29] (table1 MCS26..28) =", bt[0,26:29].tolist())
    print("beta_tensor[1,26:29] (table2 MCS26..28) =", bt[1,26:29].tolist())

    # sinr: [batch=1, num_ofdm_symbols=2, num_subcarriers=4, num_ut=4, num_streams=1]
    g = torch.Generator().manual_seed(0)
    sinr_db = torch.rand(1, 2, 4, 4, 1, generator=g) * 30
    sinr = (10 ** (sinr_db / 10)).to(dev)
    mcs = torch.tensor([[27, 28, 28, 0]], device=dev)
    tab = torch.tensor([[2, 2, 1, 2]], device=dev)
    for per_stream in (False, True):
        out = eesm(sinr, mcs, mcs_table_index=tab, per_stream=per_stream)
        print(f"per_stream={per_stream}: users (mcs,table)=[(27,2),(28,2),(28,1),(0,2)] -> sinr_eff =", out.flatten().tolist())
        print("   isnan per user:", torch.isnan(out).reshape(out.shape[0], out.shape[1], -1).any(-1).flatten().tolist())

    # Intermediate arithmetic with beta = 0 (as in effective_sinr.py:420-427)
    b = torch.tensor(0.0, device=dev); s = torch.tensor(5.0, device=dev)
    e = torch.exp(-s / b); l = torch.log(e / 1.0); r = -b * l
    print("beta=0: exp(-s/beta) =", e.item(), " log(mean) =", l.item(), " -beta*log =", r.item(), " clamp ->", torch.clamp(r, 1e-3, 1e3).item())

    # Control: replace the zero-filled entry by a positive beta and confirm patch took effect
    eesm._beta_tensor = eesm._beta_tensor.clone()
    eesm._beta_tensor[1, 28] = eesm._beta_tensor[1, 27]
    print("[control] beta_tensor[1,28] after patch =", eesm.beta_tensor[1, 28].item())
    out = eesm(sinr, mcs, mcs_table_index=tab, per_stream=False)
    print("[control] sinr_eff =", out.flatten().tolist(), " any NaN:", bool(torch.isnan(out).any()))
