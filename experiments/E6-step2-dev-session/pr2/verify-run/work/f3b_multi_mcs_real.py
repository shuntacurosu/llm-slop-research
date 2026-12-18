"""Finding 3 (reach): one shared SNR grid for several MCS with the real sim_ber; one MCS saturated."""
import os, sys, tempfile, traceback, time
import numpy as np, torch
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
banner()
torch.manual_seed(0)
phy = PHYAbstraction(device="cpu")
tmpd = tempfile.mkdtemp(dir=os.path.dirname(__file__))
fn = os.path.join(tmpd, "multi.json")
snr = np.linspace(-5, 5, 5)
t0 = time.time()
try:
    out = phy.new_bler_table(snr, [24, 200], {"category": {0: {"index": {1: {"MCS": [0, 5, 27]}}}}},
                             filename=fn, verbose=True, batch_size=100, max_mc_iter=5)
    print("returned OK")
except Exception as e:
    print("RAISED:", type(e).__name__, "|", str(e).splitlines()[0][:100])
print("elapsed %.1fs" % (time.time() - t0))
for m in [m for m in (0, 5, 27) if m in phy.bler_table["category"][0]["index"][1]["MCS"]]:
    e = get_entry(phy.bler_table, 0, 1, m)
    print("MCS", m, "SNR", [round(x, 1) for x in e["SNR_db"]], {k: [round(b, 3) for b in v["BLER"]] for k, v in e["CBS"].items()})
f = PHYAbstraction.load_table(fn)
print("file MCS:", list(f["category"][0]["index"][1]["MCS"]), " filename appended:", fn in phy.bler_table_filenames)
