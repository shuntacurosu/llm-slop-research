"""Findings 6, 7, 8, 11 (run on NEW and OLD code)."""
import json
import os
import sys
import tempfile
import warnings

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
from sionna.phy.nr.utils import MCSDecoderNR

banner()
torch.manual_seed(0)
base = tempfile.mkdtemp(dir=os.path.dirname(__file__))
fake = make_fake_sim_ber()
SNR = [0.0, 10.0, 20.0]

# ---------------- Finding 6: interleaved appends from two jobs ----------------
print("===== F6: two jobs appending to the same file, interleaved =====")
fn = os.path.join(base, "shared.json")
patch_sim_ber(fake)
PHYAbstraction(device="cpu").new_bler_table(SNR, [24], {"category": {0: {"index": {1: {"MCS": [5]}}}}},
                                            filename=fn, verbose=False)
state = {"inside": False, "done": False}


def sim_job_a(channel, ebno_dbs, *a, **k):
    # Job A is in the middle of its run (file already read at start); job B runs to completion now.
    if not state["done"] and not state["inside"]:
        state["inside"] = True
        job_b = PHYAbstraction(device="cpu")
        job_b.new_bler_table(SNR, [24], {"category": {0: {"index": {1: {"MCS": [4]}}}}},
                             filename=fn, write_mode="a", verbose=False)
        print("  after job B finished, file MCS:", sorted(PHYAbstraction.load_table(fn)["category"][0]["index"][1]["MCS"]))
        state["inside"] = False
        state["done"] = True
    return fake(channel, ebno_dbs)


patch_sim_ber(sim_job_a)
job_a = PHYAbstraction(device="cpu")
job_a.new_bler_table(SNR, [24], {"category": {0: {"index": {1: {"MCS": [3]}}}}},
                     filename=fn, write_mode="a", verbose=False)
restore_sim_ber()
print("  after job A finished, file MCS:", sorted(PHYAbstraction.load_table(fn)["category"][0]["index"][1]["MCS"]),
      "(expected 3, 4, 5 if no loss)")
# Control: sequential (non-overlapping) appends keep everything
fn_seq = os.path.join(base, "seq.json")
patch_sim_ber(fake)
for m in (5, 4, 3):
    PHYAbstraction(device="cpu").new_bler_table(SNR, [24], {"category": {0: {"index": {1: {"MCS": [m]}}}}},
                                                filename=fn_seq, write_mode="a", verbose=False)
restore_sim_ber()
print("  CONTROL sequential appends, file MCS:", sorted(PHYAbstraction.load_table(fn_seq)["category"][0]["index"][1]["MCS"]))

# ---------------- Finding 7: "No BLER table found" warning ----------------
print("\n===== F7: missing file warning =====")
for arg in (os.path.join(base, "missing.json"), []):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            phy = PHYAbstraction(load_bler_tables_from=arg, device="cpu")
            res = "constructed; bler_table=" + json.dumps(phy.bler_table)
        except Exception as e:
            res = "RAISED " + type(e).__name__ + " " + str(e)[:60]
    print(f"  load_bler_tables_from={arg!r}: {res}")
    print("   warnings:", [str(x.message)[:70] for x in w])
    print("   bler_table == {}:", phy.bler_table == {} if "constructed" in res else None)

# Control: same setter logic with the suggested condition (copy of the setter, not editing src)
if hasattr(PHYAbstraction, "_update_interpolation"):
    from sionna.phy.utils import DeepUpdateDict, dict_keys_to_int, to_list

    orig_prop = PHYAbstraction.bler_table_filenames

    def fixed_setter(self, value):
        self._bler_table_filenames = to_list(value)
        self._bler_table = DeepUpdateDict({"category": {}})
        for f in self._bler_table_filenames:
            try:
                with open(f, "r", encoding="utf-8") as file:
                    self._bler_table.deep_update(json.load(file, object_hook=dict_keys_to_int),
                                                 stop_at_keys=("CBS", "SNR_db"))
            except FileNotFoundError:
                warnings.warn(f"BLER table file '{f}' does not exist. Skipping...", UserWarning, stacklevel=2)
        if not self._bler_table["category"]:  # <- control change
            warnings.warn("No BLER table found. You can generate them via PHYAbstraction.new_bler_table method.",
                          UserWarning, stacklevel=2)
        self.validate_bler_table()
        self._update_interpolation()

    PHYAbstraction.bler_table_filenames = property(orig_prop.fget, fixed_setter)
    try:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            PHYAbstraction(load_bler_tables_from=os.path.join(base, "missing.json"), device="cpu")
        print("  CONTROL fixed condition warnings:", [str(x.message)[:70] for x in w])
    finally:
        PHYAbstraction.bler_table_filenames = orig_prop

# ---------------- Finding 8: returned table aliases internal table ----------------
print("\n===== F8: aliasing of returned table =====")
patch_sim_ber(fake)
phy = PHYAbstraction(device="cpu")
snr_in = list(SNR)
t = phy.new_bler_table(snr_in, [24, 100], {"category": {0: {"index": {1: {"MCS": [3, 4]}}}}}, verbose=False)
restore_sim_ber()
e_int = get_entry(phy.bler_table, 0, 1, 3)
e_ret = get_entry(t, 0, 1, 3)
print("  CBS dict shared:", e_int["CBS"] is e_ret["CBS"], "| SNR list shared:", e_int["SNR_db"] is e_ret["SNR_db"],
      "| MCS3/MCS4 share SNR list:", get_entry(t, 0, 1, 3)["SNR_db"] is get_entry(t, 0, 1, 4)["SNR_db"],
      "| SNR list is caller's input list:", e_ret["SNR_db"] is snr_in)
b_before = phy.get_bler(3, 1, 0, 24, 1.0).item()
e_ret["CBS"].clear()
print("  after t[...]['CBS'].clear(): internal CBS =", get_entry(phy.bler_table, 0, 1, 3)["CBS"],
      "| get_bler(3,cbs24,0dB) before/after:", b_before, phy.get_bler(3, 1, 0, 24, 1.0).item())
get_entry(t, 0, 1, 4)["SNR_db"].append(99.0)
print("  after appending to MCS4 SNR list of the returned table: internal MCS3 SNR_db =", get_entry(phy.bler_table, 0, 1, 3)["SNR_db"])

# ---------------- Finding 11: non-integer MCS ----------------
print("\n===== F11: non-integer MCS in sim_set =====")
dec = MCSDecoderNR(device="cpu")
log = []
patch_sim_ber(make_fake_sim_ber(log=log))
phy = PHYAbstraction(device="cpu")
default14 = get_entry(phy.bler_table, 0, 1, 14)["SNR_db"][:2]
try:
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        out = phy.new_bler_table(SNR, [24], {"category": {0: {"index": {1: {"MCS": [14.5]}}}}}, verbose=False)
    print("  returned; keys:", list(out["category"][0]["index"][1]["MCS"]), "| warnings:", [str(x.message)[:60] for x in w])
except Exception as e:
    print("  RAISED:", type(e).__name__, str(e)[:100])
finally:
    restore_sim_ber()
print("  sim params:", log)
print("  MCSDecoderNR(14,1,0) =", [round(float(v), 6) for v in dec(14, 1, 0)], " MCSDecoderNR(15,1,0) =", [round(float(v), 6) for v in dec(15, 1, 0)])
print("  internal MCS keys near 14:", [k for k in phy.bler_table["category"][0]["index"][1]["MCS"] if 13 <= k <= 15])
print("  MCS14 SNR_db before:", default14, "after:", get_entry(phy.bler_table, 0, 1, 14)["SNR_db"][:2] if 14 in phy.bler_table["category"][0]["index"][1]["MCS"] else None)
