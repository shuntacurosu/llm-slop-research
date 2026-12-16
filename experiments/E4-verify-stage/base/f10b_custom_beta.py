"""Finding 10 (custom beta table of unequal length) + Finding 17 control."""
import json, os, torch
from sionna.phy import config
from sionna.phy.utils import db_to_lin, lin_to_db
from sionna.sys import EESM, PHYAbstraction
import sionna.sys.effective_sinr as es
config.device = "cpu"; config.seed = 2
print("module:", es.__file__)
here = os.path.dirname(os.path.abspath(__file__))
default = json.load(open(os.path.join(os.path.dirname(es.__file__), "esm_params/eesm_beta_table.json")))
custom = {"index": {"1": default["index"]["1"][:10], "2": default["index"]["2"]}}
fn = os.path.join(here, "beta_custom_short_table1.json")
json.dump(custom, open(fn, "w"))
eesm = EESM(load_beta_table_from=fn)
sinr = db_to_lin(torch.full((14, 12, 1, 1), 10.0))
print("custom table1 len 10: eesm(MCS 9, table 1) =", lin_to_db(eesm(sinr, torch.tensor([9]), 1)).tolist(),
      " eesm(MCS 15, table 1) =", eesm(sinr, torch.tensor([15]), 1).tolist())
phy = PHYAbstraction(sinr_effective_fun=eesm)
out = phy(torch.tensor([15]), sinr=sinr, mcs_table_index=1, mcs_category=0)
print("PHYAbstraction(MCS 15 valid in 38.214 table 1, custom short beta): sinr_eff", out[2].tolist(), "tbler", out[3].tolist(), "harq", out[1].tolist())
phy_def = PHYAbstraction()
out = phy_def(torch.tensor([15]), sinr=sinr, mcs_table_index=1, mcs_category=0)
print("[control default beta] sinr_eff", lin_to_db(out[2]).tolist(), "tbler", out[3].tolist())
# Finding 17 control: the proposed condition would fire
p_empty = PHYAbstraction(load_bler_tables_from="does_not_exist.json")
print("F17: bler_table == {} ->", p_empty.bler_table == {}, "; not bler_table['category'] ->", not p_empty.bler_table["category"])
