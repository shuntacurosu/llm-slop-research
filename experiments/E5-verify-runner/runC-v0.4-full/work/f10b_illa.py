"""Finding 10: does the NaN from padded beta reach a user-visible output in default flows? custom unequal beta table."""
import json, os, torch
from common import header
from sionna.sys import EESM, PHYAbstraction, InnerLoopLinkAdaptation
header(EESM, PHYAbstraction)
pa = PHYAbstraction(device="cpu")
print("[F10b] bler_table_interp[cat, table2, MCS28] all inf? cat0:", torch.isinf(pa.bler_table_interp[0, 1, 28]).all().item(),
      "cat1:", torch.isinf(pa.bler_table_interp[1, 1, 28]).all().item())
# ILLA via sinr path with table 2: compare against a version where padded beta is replaced by a finite value (control)
illa = InnerLoopLinkAdaptation(pa, device="cpu")
s = torch.rand(4, 14, 12, 3, 1, generator=torch.Generator().manual_seed(0)) * 300 + 1
m0 = illa(sinr=s, mcs_table_index=2, mcs_category=1)
pa._sinr_effective_fun._beta_tensor[1, 28] = 100.0  # remove the zero pad
m1 = illa(sinr=s, mcs_table_index=2, mcs_category=1)
print("[F10b] ILLA table2 MCS with zero-pad beta:", m0.flatten().tolist())
print("[F10b] ILLA table2 MCS with finite pad   :", m1.flatten().tolist(), "identical:", torch.equal(m0, m1))
# custom beta table with unequal lengths: table 1 truncated to 20 entries, table 2 full
d = json.load(open(os.path.join(os.path.dirname(EESM.__module__ and __import__("sionna.sys.effective_sinr", fromlist=["x"]).__file__), "esm_params", "eesm_beta_table.json")))
d["index"]["1"] = d["index"]["1"][:20]
fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen", "beta_short_t1.json"); json.dump(d, open(fn, "w"))
e = EESM(load_beta_table_from=fn, device="cpu")
x = torch.full((1, 4, 8, 1, 1), 100.0)
print("[F10b] custom beta table (t1 has 20 entries), MCS 22 table 1 ->", e(x, torch.tensor([[22]]), mcs_table_index=1).item())
pa2 = PHYAbstraction(sinr_effective_fun=e, device="cpu")
out = pa2(torch.tensor([[22]]), sinr=x, mcs_table_index=1, mcs_category=1)
print("[F10b] PHYAbstraction with that table, MCS22 t1 @20 dB flat: sinr_eff", out[2].tolist(), "tbler", out[3].tolist(), "harq", out[1].tolist())
