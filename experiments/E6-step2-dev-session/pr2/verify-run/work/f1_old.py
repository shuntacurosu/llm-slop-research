"""Finding 1 on OLD code: append scenario and unsorted cb_sizes (reload path)."""
import os, sys, tempfile, warnings
import torch
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
banner()
SNR = [-5.0, 0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0]
SIM_SET = {"category": {0: {"index": {1: {"MCS": [27]}}}}}
patch_sim_ber(make_fake_sim_ber())
tmpd = tempfile.mkdtemp(dir=os.path.dirname(__file__))
fn = os.path.join(tmpd, "t.json")
phy = PHYAbstraction(device="cpu")
phy.new_bler_table(SNR, [100, 2000], SIM_SET, filename=fn, verbose=False)
phy.new_bler_table(SNR, [24], SIM_SET, filename=fn, write_mode="a", verbose=False)
print("OLD append: file CBS keys:", list(get_entry(PHYAbstraction.load_table(fn), 0, 1, 27)["CBS"]))
fn2 = os.path.join(tmpd, "u.json")
phy.new_bler_table(SNR, [2000, 100], SIM_SET, filename=fn2, verbose=False)
print("OLD unsorted cb_sizes: new_bler_table returned; get_bler(27,cbs500,5dB) on same object =", phy.get_bler(27, 1, 0, 500, 10 ** 0.5).item(), "(stale default interpolation)")
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    p2 = PHYAbstraction(load_bler_tables_from=fn2, device="cpu")
print("OLD reload of unsorted file: get_bler =", p2.get_bler(27, 1, 0, 500, 10 ** 0.5).item(), "| warnings:", [str(x.message).split("Error:")[-1].strip()[:40] for x in w])
restore_sim_ber()
