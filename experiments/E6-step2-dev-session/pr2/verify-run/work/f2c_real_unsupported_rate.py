"""Finding 2 (valid-input path): real sim_ber, valid MCS of a table not in the defaults whose coderate < 1/5."""
import os, sys, io, contextlib, traceback
import torch
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
from sionna.phy.nr.utils import MCSDecoderNR
banner()
dec = MCSDecoderNR(device="cpu")
low = [m for m in range(0, 28) if float(dec(m, 3, 0)[1]) < 0.2]
print("cat0/table3 MCS with coderate < 1/5:", low, "; defaults have cat0 tables:", list(PHYAbstraction(device="cpu").bler_table["category"][0]["index"]))
for variant in ("new-table-only-low", "mixed-low-and-supported"):
    mcs_list = low[:2] if variant == "new-table-only-low" else low[:1] + [10]
    phy = PHYAbstraction(device="cpu")
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            phy.new_bler_table([0.0, 5.0], [24], {"category": {0: {"index": {3: {"MCS": mcs_list}}}}},
                               verbose=True, batch_size=50, max_mc_iter=2)
        res = "returned OK"
    except Exception as e:
        res = "RAISED " + type(e).__name__ + ": " + str(e)
    errs = sorted(set(l.strip() for l in buf.getvalue().splitlines() if "Error message" in l))
    print(f"{variant} MCS={mcs_list}: {res} | sim errors logged: {errs}")
