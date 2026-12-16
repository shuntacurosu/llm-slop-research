"""Finding 4: tables added after construction are not interpolated."""
import os
import time
import warnings
import numpy as np
import torch
import sionna.sys.phy_abstraction as pa_mod
from sionna.phy import config
from sionna.phy.utils import db_to_lin
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation

warnings.simplefilter("ignore")
config.device = "cpu"
config.seed = 5
print("phy_abstraction module:", pa_mod.__file__)
here = os.path.dirname(os.path.abspath(__file__))
tbl_dir = os.path.join(os.path.dirname(pa_mod.__file__), "bler_tables")

# ---- (a0) reviewer's example: category 1, table 3, MCS 5 -> coderate < 1/5, cannot be simulated ----
phy0 = PHYAbstraction()
new0 = phy0.new_bler_table(snr_dbs=[0.0, 5.0], cb_sizes=[100], sim_set={"category": {1: {"index": {3: {"MCS": [5]}}}}},
                           batch_size=10, max_mc_iter=1, early_stop=False, verbose=False)
print("reviewer example (cat1, tab3, MCS5): simulated entries =", new0["category"][1]["index"][3]["MCS"])
# ---- (a) new_bler_table: category 0, table 2, MCS 5 (absent from default PUSCH_table2, simulatable) ----
phy = PHYAbstraction()
print("MCS 5 in default PUSCH table2 (cat 0)?", 5 in phy.bler_table["category"][0]["index"][2]["MCS"])
print("before: get_bler(MCS5, tab2, cat0, cbs 1000, 10 dB) =",
      phy.get_bler(5, 2, 0, 1000, db_to_lin(torch.tensor([10.0]))).tolist())
t0 = time.time()
new = phy.new_bler_table(
    snr_dbs=np.linspace(-6, 12, 7).tolist(), cb_sizes=[24, 500, 1000, 2000],
    sim_set={"category": {0: {"index": {2: {"MCS": [5]}}}}},
    batch_size=200, max_mc_iter=3, early_stop=False, verbose=False)
print(f"new_bler_table done in {time.time()-t0:.1f}s; MCS 5 now in bler_table:",
      5 in phy.bler_table["category"][0]["index"][2]["MCS"])
print("simulated BLER CBS 1000:", np.round(new["category"][0]["index"][2]["MCS"][5]["CBS"][1000]["BLER"], 3).tolist())
snr = db_to_lin(torch.tensor([10.0]))
print("after: get_bler(MCS5, tab2, cat0, cbs 1000, 10 dB) =", phy.get_bler(5, 2, 0, 1000, snr).tolist())
sinr = db_to_lin(torch.full((14, 48, 1, 1), 10.0))
nb, harq, se, tbler, bler = phy(torch.tensor([5]), sinr=sinr, mcs_table_index=2, mcs_category=0)
print("after: PHYAbstraction(MCS5, table2, cat0, 10 dB): tbler", tbler.tolist(), "harq", harq.tolist())

# control: re-run interpolation explicitly
phy._interpolate_bler(); phy._interpolate_snr()
print("[control after re-interp] get_bler =", phy.get_bler(5, 2, 0, 1000, snr).tolist())
nb, harq, se, tbler, bler = phy(torch.tensor([5]), sinr=sinr, mcs_table_index=2, mcs_category=0)
print("[control] PHYAbstraction tbler", tbler.tolist(), "harq", harq.tolist())

# ---- (b) setter: start with PUSCH only, then set default list incl. PDSCH ----
phy2 = PHYAbstraction(load_bler_tables_from=os.path.join(tbl_dir, "PUSCH_table1.json"))
print("\ninterp shape (PUSCH only):", tuple(phy2.bler_table_interp.shape))
phy2.bler_table_filenames = [os.path.join(tbl_dir, f) for f in
                             ["PUSCH_table1.json", "PDSCH_table1.json"]]
print("after setter: categories in bler_table:", list(phy2.bler_table["category"].keys()),
      "interp shape:", tuple(phy2.bler_table_interp.shape))
try:
    print("get_bler(cat 1) =", phy2.get_bler(10, 1, 1, 1000, snr).tolist())
except Exception as e:
    print("get_bler(cat 1) raised:", type(e).__name__, e)
try:
    print("ILLA(cat 1) =", InnerLoopLinkAdaptation(phy2)(sinr_eff=snr, num_allocated_re=torch.tensor([672]), mcs_category=1).tolist())
except Exception as e:
    print("ILLA(cat 1) raised:", type(e).__name__, e)
phy2.cbs_interp_min_max_delta = phy2.cbs_interp_min_max_delta  # documented setter re-triggers interpolation
print("[control after grid setter] interp shape:", tuple(phy2.bler_table_interp.shape),
      "get_bler(cat 1) =", phy2.get_bler(10, 1, 1, 1000, snr).tolist())
