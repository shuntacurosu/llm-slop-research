
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import os, json
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation, EESM
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out5"); os.makedirs(OUT, exist_ok=True)
default = json.load(open(os.path.join(os.path.dirname(_es.__file__), "esm_params", "eesm_beta_table.json")))
# Separate observation: a custom beta table where table 2 is shorter than table 1 -> zero-filled betas for valid MCS
short = {"index": {"1": default["index"]["1"], "2": default["index"]["2"][:20]}}
full = {"index": {"1": default["index"]["1"], "2": default["index"]["2"]}}
fs, ff = os.path.join(OUT, "beta_table2_len20.json"), os.path.join(OUT, "beta_full_copy.json")
json.dump(short, open(fs, "w")); json.dump(full, open(ff, "w"))
for dev in DEVICES:
    print("\n==== device", dev)
    sinr = torch.full((1, 2, 8, 3, 1), 1.0, device=dev)
    sinr[..., 0, :] = 10 ** 2.6; sinr[..., 1, :] = 10 ** 3.0; sinr[..., 2, :] = 10 ** 1.5  # 26, 30, 15 dB
    for name, eesm in [("default", EESM(device=dev)), ("custom (table2 len 20)", EESM(load_beta_table_from=fs, device=dev)),
                       ("custom full copy (control)", EESM(load_beta_table_from=ff, device=dev))]:
        phy = PHYAbstraction(sinr_effective_fun=eesm, device=dev)
        illa = InnerLoopLinkAdaptation(phy, bler_target=0.1, device=dev)
        try:
            mcs = illa(sinr=sinr, mcs_table_index=2, mcs_category=1).tolist()
        except Exception as e:
            mcs = f"{type(e).__name__}: {e}"
        se = eesm(sinr, torch.full((1, 3), 24, device=dev), mcs_table_index=2)
        print(f"   {name}: beta_tensor shape={tuple(eesm.beta_tensor.shape)} beta[1,24]={eesm.beta_tensor[1,24].item():.2f}; "
              f"ILLA PDSCH table2 MCS for UTs at (26,30,15) dB = {mcs}; EESM(MCS24,table2) sinr_eff = {se.tolist()}")
