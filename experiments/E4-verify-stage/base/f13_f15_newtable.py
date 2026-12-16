"""Findings 13 and 15: new_bler_table file handling."""
import json, os, shutil, warnings
import numpy as np
import torch
import sionna.sys.phy_abstraction as pa_mod
from sionna.phy import config
from sionna.sys import PHYAbstraction

warnings.simplefilter("ignore")
config.device = "cpu"; config.seed = 9
print("phy_abstraction module:", pa_mod.__file__)
here = os.path.dirname(os.path.abspath(__file__))
src_tbl = os.path.join(os.path.dirname(pa_mod.__file__), "bler_tables", "PUSCH_table2.json")
SIM = dict(batch_size=10, max_mc_iter=1, early_stop=False, verbose=False)
SET5 = {"category": {0: {"index": {2: {"MCS": [5]}}}}}
phy = PHYAbstraction()

def summarize(fn):
    raw = open(fn, encoding="utf-8").read()
    try:
        t = json.loads(raw)
        mcs = t["category"]["0"]["index"]["2"]["MCS"]
        return f"valid JSON, {len(raw)} chars, MCS keys={sorted(int(k) for k in mcs)}, MCS5 CBS={sorted(int(k) for k in mcs.get('5',{}).get('CBS',{}))}"
    except Exception as e:
        return f"INVALID JSON ({type(e).__name__}), {len(raw)} chars"

# ---------------- Finding 13 ----------------
print("\n--- Finding 13 ---")
cbs_np = np.arange(24, 125, 100)
print("cb_sizes:", cbs_np, "element type after to_list:", type(list(cbs_np)[0]).__name__)
fn = os.path.join(here, "f13_existing.json"); shutil.copy(src_tbl, fn)
print("before:", summarize(fn))
try:
    phy.new_bler_table([0.0, 5.0], cbs_np, SET5, filename=fn, write_mode="a", **SIM)
    print("no exception")
except Exception as e:
    print("raised:", type(e).__name__, e)
print("after :", summarize(fn))
# control: Python ints
fn2 = os.path.join(here, "f13_control.json"); shutil.copy(src_tbl, fn2)
phy_c = PHYAbstraction()
phy_c.new_bler_table([0.0, 5.0], [int(c) for c in cbs_np], SET5, filename=fn2, write_mode="a", **SIM)
print("control (python int cb_sizes):", summarize(fn2))

# ---------------- Finding 15 ----------------
print("\n--- Finding 15 ---")
fn3 = os.path.join(here, "f15_table.json")
if os.path.exists(fn3): os.remove(fn3)
p1 = PHYAbstraction()
p1.new_bler_table([0.0, 5.0], [24, 124], SET5, filename=fn3, write_mode="w", **SIM)
print("run 1 (w, CBS 24,124):", summarize(fn3))
p2 = PHYAbstraction(load_bler_tables_from=fn3)
print("p2 in-memory MCS5 CBS before run 2:", sorted(p2.bler_table["category"][0]["index"][2]["MCS"][5]["CBS"]))
p2.new_bler_table([0.0, 5.0], [224], SET5, filename=fn3, write_mode="a", **SIM)
print("run 2 (a, same SNR grid, CBS 224):", summarize(fn3))
print("p2 in-memory MCS5 CBS after run 2:", sorted(p2.bler_table["category"][0]["index"][2]["MCS"][5]["CBS"]))
# control: append a different MCS -> run-1 data kept
fn4 = os.path.join(here, "f15_control.json")
if os.path.exists(fn4): os.remove(fn4)
PHYAbstraction().new_bler_table([0.0, 5.0], [24, 124], SET5, filename=fn4, write_mode="w", **SIM)
PHYAbstraction().new_bler_table([0.0, 5.0], [224], {"category": {0: {"index": {2: {"MCS": [6]}}}}}, filename=fn4, write_mode="a", **SIM)
t = json.load(open(fn4))["category"]["0"]["index"]["2"]["MCS"]
print("control (append MCS 6): MCS5 CBS =", sorted(int(k) for k in t["5"]["CBS"]), "MCS6 CBS =", sorted(int(k) for k in t["6"]["CBS"]))
