"""New issue 19: a BLER table whose MCS entry has a single CBS crashes PHYAbstraction construction (QhullError not caught)."""
import os, json, torch, warnings
from common import header
from sionna.sys import PHYAbstraction
from sionna.phy import config
header(PHYAbstraction)
config.seed = 5
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen"); os.makedirs(OUT, exist_ok=True)
fn = os.path.join(OUT, "n19_single_cbs.json")
pa = PHYAbstraction()
pa.new_bler_table([0.0, 5.0, 10.0, 15.0], [24], {"category": {0: {"index": {2: {"MCS": [5]}}}}}, filename=fn, write_mode="w",
                  batch_size=20, max_mc_iter=2, early_stop=False, verbose=False)
print("[N19] file written:", list(json.load(open(fn))["category"]["0"]["index"]["2"]["MCS"]["5"]["CBS"].keys()))
try:
    PHYAbstraction(load_bler_tables_from=[fn])
    print("[N19] construction OK")
except Exception as e:
    print("[N19] PHYAbstraction(load_bler_tables_from=[file]) raised", type(e).__module__, type(e).__name__, str(e).splitlines()[0][:100])
# control: two CBS sizes -> construction OK
fn2 = os.path.join(OUT, "n19_two_cbs.json")
pa.new_bler_table([0.0, 5.0, 10.0, 15.0], [24, 100], {"category": {0: {"index": {2: {"MCS": [5]}}}}}, filename=fn2, write_mode="w",
                  batch_size=20, max_mc_iter=2, early_stop=False, verbose=False)
p2 = PHYAbstraction(load_bler_tables_from=[fn2])
print("[N19-control] two-CBS file: construction OK, get_bler(MCS5,t2,cat0,24,5dB) =", p2.get_bler(5, 2, 0, 24, torch.tensor([10 ** 0.5])).item())
# Does the shipped default table contain single-CBS entries? (would crash default construction otherwise)
import glob
d = os.path.join(os.path.dirname(__import__("sionna.sys.phy_abstraction", fromlist=["x"]).__file__), "bler_tables")
singles = 0
for f in glob.glob(os.path.join(d, "*.json")):
    t = json.load(open(f))
    for c in t["category"].values():
        for ti in c["index"].values():
            for m in ti["MCS"].values():
                singles += len(m["CBS"]) == 1
print("[N19] single-CBS entries in shipped tables:", singles)
