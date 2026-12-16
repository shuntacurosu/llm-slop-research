
"""Side check (separate from item 5): same zero padding with a shorter custom beta row."""
import sys, json, os, warnings
import torch
import sionna.sys.effective_sinr as es_mod
from sionna.sys import EESM, PHYAbstraction, InnerLoopLinkAdaptation
from sionna.phy.utils import db_to_lin
dev = sys.argv[1]
print("effective_sinr:", es_mod.__file__, "device:", dev)
here = os.path.dirname(os.path.abspath(__file__))
default = json.load(open(os.path.join(os.path.dirname(es_mod.__file__), "esm_params", "eesm_beta_table.json"), encoding="utf-8"))
custom = {"index": {"1": default["index"]["1"][:20], "2": default["index"]["2"]}}
p = os.path.join(here, "item5_side_custom_beta.json")
json.dump(custom, open(p, "w", encoding="utf-8"))
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    phy_def = PHYAbstraction(device=dev)
    phy_cus = PHYAbstraction(sinr_effective_fun=EESM(load_beta_table_from=p, device=dev), device=dev)
print("custom beta_tensor shape:", tuple(phy_cus._sinr_effective_fun.beta_tensor.shape),
      "zero cells:", (phy_cus._sinr_effective_fun.beta_tensor == 0).nonzero().tolist())
sinr = db_to_lin(torch.full((2, 8, 1, 1), 28.0)).to(dev)
# PHYAbstraction, valid MCS 25 table 1 PDSCH, default validity check
for name, phy in (("default beta", phy_def), ("custom 20-entry beta", phy_cus)):
    torch.manual_seed(1)
    r = phy(torch.tensor([25], dtype=torch.int32, device=dev), sinr=sinr, mcs_table_index=1, mcs_category=1)
    print(f"{name}: PHYAbstraction MCS25/table1 -> decoded={r[0].tolist()} harq={r[1].tolist()} sinr_eff={r[2].tolist()} tbler={r[3].tolist()}")
    illa = InnerLoopLinkAdaptation(phy, device=dev)
    print(f"{name}: ILLA(table1, cat1, 28 dB) -> {illa(sinr=sinr, mcs_table_index=1, mcs_category=1).tolist()}")
# NaN -> grid index
print("get_idx_from_grid(NaN) ->", phy_def.get_idx_from_grid(torch.tensor([float('nan')]), 'snr').tolist())
