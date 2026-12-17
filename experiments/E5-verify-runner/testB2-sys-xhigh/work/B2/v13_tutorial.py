"""id 13 reachability: tutorial parameters (sinr 5..25 dB, cb_sizes [24,200,3000], max_mc_iter=15, batch_size=10)
with a low MCS added to sim_set, saved to file and reloaded."""
import os
from common import *
from sionna.sys import PHYAbstraction
banner()
torch.manual_seed(0); np.random.seed(0)
from sionna.phy import config
config.seed = 0
fn = os.path.join(HERE, "t13_tutorial.json")
if os.path.exists(fn): os.remove(fn)
phy = PHYAbstraction()
sim_set = {"category": {1: {"index": {2: {"MCS": [0, 16]}}}}}
tab = phy.new_bler_table(np.linspace(5, 25, 25), [24, 200, 3000], sim_set, filename=fn,
                         max_mc_iter=15, batch_size=10, verbose=False)
for mcs, v in tab["category"][1]["index"][2]["MCS"].items():
    print(f"MCS{mcs}: nonzero BLER per CBS:", {k: sum(x > 0 for x in b["BLER"]) for k, b in v["CBS"].items()},
          "first 3 BLER per CBS:", {k: [round(x, 2) for x in b["BLER"][:3]] for k, b in v["CBS"].items()})
catch(lambda: PHYAbstraction(load_bler_tables_from=fn), "PHYAbstraction(load=t13_tutorial.json)")
catch(lambda: setattr(phy, "bler_interp_delta", 0.01), "same object: bler_interp_delta setter after new_bler_table")
orig = patch_method(PHYAbstraction, "_interpolate_snr", "except ValueError as e:", "except (ValueError, RuntimeError) as e:")
p2, _, _ = catch(lambda: PHYAbstraction(load_bler_tables_from=fn), "PATCHED PHYAbstraction(load=t13_tutorial.json)")
out = p2(torch.tensor([0, 16], dtype=torch.int32), sinr_eff=torch.tensor([10.0, 100.0]),
         num_allocated_re=torch.tensor([1000, 1000], dtype=torch.int32), mcs_table_index=2, mcs_category=1)
print("PATCHED call MCS[0,16] cat1 tab2 @ [10,20] dB: bler", out[4].tolist(), "harq", out[1].tolist())
setattr(PHYAbstraction, "_interpolate_snr", orig)
