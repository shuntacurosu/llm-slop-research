"""Finding 1: append of a smaller CBS -> unsorted CBS keys -> BLER interp fails -> inf."""
import json
import os
import sys
import tempfile
import warnings

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa

banner()
torch.manual_seed(0)
np.random.seed(0)

SNR = [-5.0, 0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0]
SIM_SET = {"category": {0: {"index": {1: {"MCS": [27]}}}}}


def illa_mcs(phy, sinr_lin=1000.0):
    illa = InnerLoopLinkAdaptation(phy, bler_target=0.1, device="cpu")
    return illa(
        sinr_eff=torch.tensor([sinr_lin]),
        num_allocated_re=torch.tensor([1000], dtype=torch.int32),
        mcs_table_index=1,
        mcs_category=0,
    ).item()


def scenario(label, use_file, sort_patch=False):
    print(f"\n===== {label} (use_file={use_file}, sort_patch={sort_patch}) =====")
    patch_sim_ber(make_fake_sim_ber())
    orig = PHYAbstraction._get_bler_curves
    calls = {"n": 0}
    if sort_patch:
        def patched(self, entry):
            calls["n"] += 1
            cbs, mat = orig(self, entry)
            order = np.argsort(cbs)
            return cbs[order], mat[order]
        PHYAbstraction._get_bler_curves = patched
    try:
        phy = PHYAbstraction(device="cpu")
        print("default MCS27 present:", 27 in phy.bler_table["category"][0]["index"][1]["MCS"])
        print("ILLA @30dB default tables:", illa_mcs(phy))
        tmpd = tempfile.mkdtemp(dir=os.path.dirname(__file__))
        fn = os.path.join(tmpd, "t.json") if use_file else None
        phy.new_bler_table(SNR, [100, 2000], SIM_SET, filename=fn, verbose=False)
        b1 = phy.get_bler(27, 1, 0, 500, 10 ** 0.5).item()
        print("after first call: CBS keys", list(get_entry(phy.bler_table, 0, 1, 27)["CBS"]),
              "get_bler(27,cbs=500,5dB)=", b1, " ILLA@30dB=", illa_mcs(phy))
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            phy.new_bler_table(SNR, [24], SIM_SET, filename=fn, write_mode="a", verbose=False)
        for x in w:
            print("  WARNING:", x.category.__name__, str(x.message).replace("\n", " | ")[:200])
        keys = list(get_entry(phy.bler_table, 0, 1, 27)["CBS"])
        b2 = phy.get_bler(27, 1, 0, 500, 10 ** 0.5).item()
        print("after append: CBS keys", keys, "get_bler(27,cbs=500,5dB)=", b2,
              " ILLA@30dB=", illa_mcs(phy))
        if fn:
            ft = PHYAbstraction.load_table(fn)
            print("file CBS order:", list(get_entry(ft, 0, 1, 27)["CBS"]))
            # Reload file in a fresh object (public API)
            with warnings.catch_warnings(record=True) as w2:
                warnings.simplefilter("always")
                phy2 = PHYAbstraction(load_bler_tables_from=fn, device="cpu")
            print("fresh PHYAbstraction(load_bler_tables_from=file): get_bler=",
                  phy2.get_bler(27, 1, 0, 500, 10 ** 0.5).item(),
                  "warnings:", [str(x.message)[:80].replace("\n", " ") for x in w2])
        if sort_patch:
            print("sort patch called", calls["n"], "times")
    finally:
        PHYAbstraction._get_bler_curves = orig
        restore_sim_ber()


scenario("append smaller CBS, internal table", use_file=False)
scenario("append smaller CBS, with file", use_file=True)
scenario("CONTROL: sorted CBS in _get_bler_curves", use_file=True, sort_patch=True)

# Sub-claim: unsorted user input cb_sizes / snr_dbs
print("\n===== unsorted user input =====")
patch_sim_ber(make_fake_sim_ber())
try:
    for label, snr, cbs in [
        ("cb_sizes=[2000,100]", SNR, [2000, 100]),
        ("snr_dbs reversed", SNR[::-1], [100, 2000]),
    ]:
        phy = PHYAbstraction(device="cpu")
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            phy.new_bler_table(snr, cbs, SIM_SET, verbose=False)
        print(label, "-> get_bler(27,cbs=500,5dB)=", phy.get_bler(27, 1, 0, 500, 10 ** 0.5).item(),
              "warnings:", [str(x.message).split("Error:")[-1].strip()[:60] for x in w])
finally:
    restore_sim_ber()
