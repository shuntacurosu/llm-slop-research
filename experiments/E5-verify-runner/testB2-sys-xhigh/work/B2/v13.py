"""id 13: single-CBS table -> griddata QhullError (RuntimeError) not caught in _interpolate_snr."""
import os, json
from common import *
from sionna.sys import PHYAbstraction
from scipy.spatial import QhullError
banner()
torch.manual_seed(0); np.random.seed(0)
from sionna.phy import config
config.seed = 0
print("QhullError MRO:", [c.__name__ for c in QhullError.__mro__])

f13 = os.path.join(HERE, "t13.json")
if os.path.exists(f13): os.remove(f13)
phy0, _, _ = catch(lambda: PHYAbstraction(load_bler_tables_from=""), "construct empty (generator object)")
sim_set = {"category": {0: {"index": {1: {"MCS": [10]}}}}}
tab, exc, _ = catch(lambda: phy0.new_bler_table([0, 5, 10, 15, 20], [1024], sim_set, filename=f13,
                                                  batch_size=20, max_mc_iter=3, verbose=False), "new_bler_table cb_sizes=[1024]")
print("t13.json content:", open(f13).read().replace("\n", "").replace(" ", "")[:400])

# (a) reported scenario: load the generated table
catch(lambda: PHYAbstraction(load_bler_tables_from=f13), "PHYAbstraction(load=t13.json)")
# (b) scalar cb_sizes (docstring says "size(s)"), same outcome expected
f13b = os.path.join(HERE, "t13b.json")
if os.path.exists(f13b): os.remove(f13b)
catch(lambda: phy0.new_bler_table([0, 5, 10, 15, 20], 1024, sim_set, filename=f13b,
                                  batch_size=20, max_mc_iter=3, verbose=False), "new_bler_table cb_sizes=1024 (scalar)")
catch(lambda: PHYAbstraction(load_bler_tables_from=f13b), "PHYAbstraction(load=t13b.json)")
# (c) default tables + appended single-CBS table: whole constructor fails
defaults = [os.path.join(TABLE_DIR, x) for x in ["PUSCH_table1.json", "PUSCH_table2.json", "PDSCH_table1.json",
            "PDSCH_table2.json", "PDSCH_table3.json", "PDSCH_table4.json"]]
catch(lambda: PHYAbstraction(load_bler_tables_from=defaults + [f13]), "PHYAbstraction(defaults + t13.json)")
# (d) same object after new_bler_table: any grid setter re-interpolates -> crash
catch(lambda: setattr(phy0, "bler_interp_delta", 0.01), "phy0.bler_interp_delta = 0.01 after new_bler_table")

# (e) other trigger from the same mechanism: >=2 CBS but all BLER equal (all-zero) -> collinear points
f13e = os.path.join(HERE, "t13e.json")
if os.path.exists(f13e): os.remove(f13e)
phy1, _, _ = catch(lambda: PHYAbstraction(load_bler_tables_from=""), "construct empty (generator 2)")
tab_e, _, _ = catch(lambda: phy1.new_bler_table([20, 25], [100, 200], sim_set, filename=f13e,
                                              batch_size=20, max_mc_iter=3, verbose=False), "new_bler_table high SNR [20,25], CBS [100,200]")
print("t13e BLERs:", {k: v["BLER"] for k, v in tab_e["category"][0]["index"][1]["MCS"][10]["CBS"].items()})
catch(lambda: PHYAbstraction(load_bler_tables_from=f13e), "PHYAbstraction(load=t13e.json)")

# Control: catch (ValueError, RuntimeError) in _interpolate_snr
orig = patch_method(PHYAbstraction, "_interpolate_snr", "except ValueError as e:", "except (ValueError, RuntimeError) as e:")
for lab, arg in [("t13", f13), ("t13b", f13b), ("defaults+t13", defaults + [f13]), ("t13e", f13e)]:
    phy, exc, msgs = catch(lambda: PHYAbstraction(load_bler_tables_from=arg), f"PATCHED PHYAbstraction(load={lab})")
    if phy is not None:
        out = phy(torch.tensor([10], dtype=torch.int32), sinr_eff=torch.tensor([100.0]),
                  num_allocated_re=torch.tensor([1000], dtype=torch.int32), mcs_table_index=1, mcs_category=0)
        print(f"   call mcs10 cat0 tab1 sinr=20dB: harq={out[1].tolist()} bler={out[4].tolist()}  snr_table finite frac(cat0,tab1,mcs10)=",
              torch.isfinite(phy.snr_table_interp[0, 0, 10]).float().mean().item())
setattr(PHYAbstraction, "_interpolate_snr", orig)
