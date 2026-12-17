"""id 13 reachability (2): tutorial SNR range / CBS list, low MCS (cat1 tab2 MCS 0 and 2)."""
import os
from common import *
from sionna.sys import PHYAbstraction
banner()
torch.manual_seed(0); np.random.seed(0)
from sionna.phy import config
config.seed = 0
fn = os.path.join(HERE, "t13_tutorial2.json")
if os.path.exists(fn): os.remove(fn)
phy = PHYAbstraction()
sim_set = {"category": {1: {"index": {2: {"MCS": [0, 2]}}}}}
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    tab = phy.new_bler_table(np.linspace(5, 25, 25), [24, 200, 3000], sim_set, filename=fn,
                             max_mc_iter=15, batch_size=10, verbose=True)
lines = [l for l in buf.getvalue().splitlines() if "failed" in l or "Error message" in l or "Invalid" in l]
print("log lines with failures:", lines[:6])
for mcs, v in tab["category"][1]["index"][2]["MCS"].items():
    print(f"MCS{mcs}: BLER per CBS (first 3):", {k: [round(x, 3) for x in b["BLER"][:3]] for k, b in v["CBS"].items()})
catch(lambda: PHYAbstraction(load_bler_tables_from=fn), "PHYAbstraction(load=t13_tutorial2.json)")
