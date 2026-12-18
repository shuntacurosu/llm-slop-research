"""Finding 3: degenerate BLER curves -> QhullError (RuntimeError) not caught."""
import os
import sys
import tempfile
import traceback
import warnings

import numpy as np
import scipy.spatial
import torch

sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa

banner()
torch.manual_seed(0)
print("QhullError is RuntimeError subclass:", issubclass(scipy.spatial.QhullError, RuntimeError),
      "ValueError subclass:", issubclass(scipy.spatial.QhullError, ValueError))
SIM_SET = {"category": {0: {"index": {1: {"MCS": [27]}}}}}
USE_REAL = os.environ.get("REAL_SIM") == "1"


def run(label, snr, cbs, curve_fn, filename=None, patch_catch=False):
    print(f"\n===== {label} (real_sim={USE_REAL}, catch_runtime_patch={patch_catch}) =====")
    if not USE_REAL:
        patch_sim_ber(make_fake_sim_ber(curve_fn))
    orig_snr, orig_bler = PHYAbstraction._interpolate_snr, PHYAbstraction._interpolate_bler
    hits = {"n": 0}
    if patch_catch:
        # Control: wrap the unstruct interpolator so that RuntimeError becomes ValueError
        # (equivalent to catching (ValueError, RuntimeError) in _interpolate_snr)
        def wrap_init(self):
            f = self._snr_interp_fun

            def g(*a, **k):
                try:
                    return f(*a, **k)
                except RuntimeError as e:
                    hits["n"] += 1
                    raise ValueError(str(e)[:60])
            self._snr_interp_fun = g
            return orig_snr(self)
        PHYAbstraction._interpolate_snr = wrap_init
    try:
        phy = PHYAbstraction(device="cpu")
        snr_before = phy.snr_table_interp.clone()
        bler_before = phy.bler_table_interp.clone()
        entry_before = get_entry(phy.bler_table, 0, 1, 27)["SNR_db"][:3]
        out = None
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            try:
                out = phy.new_bler_table(snr, cbs, SIM_SET, filename=filename, verbose=False,
                                         batch_size=50, max_mc_iter=2)
                print("returned OK")
            except Exception as e:
                print("RAISED:", type(e).__module__ + "." + type(e).__name__, "|", str(e).splitlines()[0][:100])
                print("  frames:", [(os.path.basename(f.filename), f.lineno, f.name)
                                    for f in traceback.extract_tb(e.__traceback__) if "phy_abstraction" in f.filename])
        for x in w:
            print("  WARNING:", str(x.message).replace("\n", " | ")[:140])
        e = get_entry(phy.bler_table, 0, 1, 27)
        print("bler_table MCS27 SNR_db before", entry_before, "-> now", e["SNR_db"], "CBS", {k: v["BLER"] for k, v in e["CBS"].items()})
        print("bler_table_interp changed:", (bler_before.shape != phy.bler_table_interp.shape) or not torch.allclose(bler_before, phy.bler_table_interp, equal_nan=True),
              "| snr_table_interp changed:", (snr_before.shape != phy.snr_table_interp.shape) or not torch.allclose(snr_before, phy.snr_table_interp, equal_nan=True))
        if filename:
            print("file exists:", os.path.isfile(filename))
        if patch_catch:
            print("control wrapper converted", hits["n"], "RuntimeError(s)")
        return phy
    finally:
        PHYAbstraction._interpolate_snr = orig_snr
        restore_sim_ber()


tmpd = tempfile.mkdtemp(dir=os.path.dirname(__file__))
fn = os.path.join(tmpd, "deg.json")
run("all-ones BLER, snr [-5,0], CBS [24,100]", [-5.0, 0.0], [24, 100], lambda n: [1.0] * n, filename=fn)
if not USE_REAL:
    run("single SNR point [5.0], CBS [24,100]", [5.0], [24, 100], lambda n: [0.3] * n)
    run("all-ones, single CBS [24]", [-5.0, 0.0], [24], lambda n: [1.0] * n)
    run("CONTROL all-ones (catch RuntimeError)", [-5.0, 0.0], [24, 100], lambda n: [1.0] * n, patch_catch=True)

    # setter path
    print("\n===== setter bler_table_filenames = degenerate file =====")
    phy = PHYAbstraction(device="cpu")
    try:
        phy.bler_table_filenames = [fn]
        print("setter OK")
    except Exception as e:
        print("setter RAISED:", type(e).__name__, "|", str(e).splitlines()[0][:100])
    print("\n===== constructor PHYAbstraction(load_bler_tables_from=degenerate file) =====")
    try:
        PHYAbstraction(device="cpu", load_bler_tables_from=fn)
        print("constructor OK")
    except Exception as e:
        print("constructor RAISED:", type(e).__name__, "|", str(e).splitlines()[0][:100])
