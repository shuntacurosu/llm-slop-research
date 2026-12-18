"""Finding 2: all MCS of a new (category, index) skipped -> max([]) ValueError."""
import os
import sys
import tempfile
import traceback

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
from sionna.phy.nr.utils import MCSDecoderNR

banner()
torch.manual_seed(0)

dec = MCSDecoderNR(device="cpu")
for cat, idx, mcs in [(0, 7, 3), (5, 1, 3), (0, 3, 3), (0, 4, 3), (1, 1, 3)]:
    try:
        print("MCSDecoderNR", (cat, idx, mcs), "->", [float(v) for v in dec(mcs, idx, cat)])
    except Exception as e:
        print("MCSDecoderNR", (cat, idx, mcs), "-> raises", type(e).__name__, str(e)[:80])


def run(label, sim_set, sim_fn=None, filename=None, load_from="default"):
    print(f"\n===== {label} =====")
    patch_sim_ber(sim_fn or make_fake_sim_ber())
    try:
        phy = PHYAbstraction(device="cpu", load_bler_tables_from=load_from)
        before_interp = phy.bler_table_interp.shape
        nfiles = len(phy.bler_table_filenames)
        try:
            out = phy.new_bler_table([0.0, 10.0], [24], sim_set, filename=filename, verbose=False)
            print("returned OK; keys:", {c: {i: list(v2["MCS"]) for i, v2 in v["index"].items()}
                                       for c, v in out["category"].items()})
        except Exception as e:
            print("RAISED:", type(e).__name__, e)
            tb = traceback.extract_tb(e.__traceback__)
            print("  last frames:", [(os.path.basename(f.filename), f.lineno, f.name) for f in tb[-3:]])
        print("bler_table categories/index now:",
              {c: {i: list(v2["MCS"])[:3] for i, v2 in v["index"].items()} for c, v in phy.bler_table["category"].items()})
        print("interp shape before/after:", tuple(before_interp), tuple(phy.bler_table_interp.shape),
              "filenames appended:", len(phy.bler_table_filenames) - nfiles)
        return phy
    finally:
        restore_sim_ber()


run("cat 0 index 7 (invalid index)", {"category": {0: {"index": {7: {"MCS": [3]}}}}})
run("cat 5 index 7", {"category": {5: {"index": {7: {"MCS": [3]}}}}})
run("cat 5 index 1", {"category": {5: {"index": {1: {"MCS": [3]}}}}})


# Realistic path: valid (category, index) that is new for this object and whose
# simulation raises RuntimeError (e.g., CUDA OOM), mixed with a successful one.
def oom_for_cbs24_mcs5(channel, ebno_dbs, *a, **k):
    # MCS 5 of table 2 -> raise; others -> fake curve
    if channel.num_bits_per_symbol == 2 and channel.num_info_bits == 24 and \
            abs(channel.target_coderate - float(dec(5, 2, 0)[1])) < 1e-6:
        raise RuntimeError("CUDA out of memory (simulated)")
    return make_fake_sim_ber()(channel, ebno_dbs)


tmpd = tempfile.mkdtemp(dir=os.path.dirname(__file__))
own = os.path.join(tmpd, "own.json")
# own table containing only category 0 index 1 MCS 3
patch_sim_ber(make_fake_sim_ber())
PHYAbstraction(device="cpu").new_bler_table([0.0, 10.0], [24, 100], {"category": {0: {"index": {1: {"MCS": [3]}}}}},
                                            filename=own, verbose=False)
restore_sim_ber()
fn_new = os.path.join(tmpd, "new.json")
phy = run("own table; sim_set {0:{1:[4]}, 0:{2:[5]}} with RuntimeError for (0,2,5)",
          {"category": {0: {"index": {1: {"MCS": [4]}, 2: {"MCS": [5]}}}}},
          sim_fn=oom_for_cbs24_mcs5, filename=fn_new, load_from=own)
print("MCS 4 simulated OK is in bler_table:", 4 in phy.bler_table["category"][0]["index"][1]["MCS"],
      "; get_bler(4, idx1, cbs24, 0dB)=", phy.get_bler(4, 1, 0, 24, 1.0).item(),
      "; file written:", os.path.isfile(fn_new))

# Later operations on the object
for name, op in [("cbs_interp_min_max_delta setter", lambda: setattr(phy, "cbs_interp_min_max_delta", (24, 8448, 100))),
                 ("new_bler_table again (valid)", lambda: (patch_sim_ber(make_fake_sim_ber()),
                  phy.new_bler_table([0.0, 10.0], [24], {"category": {0: {"index": {1: {"MCS": [6]}}}}}, verbose=False)))]:
    try:
        op()
        print(name, "-> OK")
    except Exception as e:
        print(name, "-> RAISED", type(e).__name__, e)
    finally:
        restore_sim_ber()

# CONTROL: make _get_batch_size_interp_mat skip empty sub-dicts
print("\n===== CONTROL: _get_batch_size_interp_mat skipping empty dicts =====")
orig = PHYAbstraction._get_batch_size_interp_mat
cnt = {"n": 0}


def patched(self):
    cnt["n"] += 1
    cats, tmax, mmax = [], [], []
    for ch, v in self._bler_table["category"].items():
        for ti, v2 in v["index"].items():
            if v2["MCS"]:
                cats.append(ch); tmax.append(ti); mmax.append(max(v2["MCS"]))
    if cats:
        return [max(cats) + 1, max(tmax), max(mmax) + 1]
    return [0, 0, 0]


PHYAbstraction._get_batch_size_interp_mat = patched
try:
    run("CONTROL cat 0 index 7", {"category": {0: {"index": {7: {"MCS": [3]}}}}})
    print("patched called", cnt["n"], "times")
finally:
    PHYAbstraction._get_batch_size_interp_mat = orig
