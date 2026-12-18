"""Finding 3: how often a saturated MCS (all-ones BLER) occurs with the real sim_ber, per seed."""
import os, sys, tempfile, io, contextlib
import numpy as np, torch
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
from sionna.phy import config
banner()
snr = np.linspace(-5, 5, 5)
for seed in range(5):
    config.seed = seed
    torch.manual_seed(seed)
    phy = PHYAbstraction(device="cpu")
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            phy.new_bler_table(snr, [24, 200], {"category": {0: {"index": {1: {"MCS": [5, 27]}}}}},
                               verbose=False, batch_size=100, max_mc_iter=5)
        res = "returned OK"
    except Exception as e:
        res = "RAISED " + type(e).__name__
    e27 = get_entry(phy.bler_table, 0, 1, 27)
    print(f"seed={seed}: {res}; MCS27 BLER", {k: v["BLER"] for k, v in e27["CBS"].items()})
