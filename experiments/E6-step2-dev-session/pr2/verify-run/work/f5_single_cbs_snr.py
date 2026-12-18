"""Finding 5: single-CBS table -> snr_table_interp varies across CBS rows when BLER has repeated values."""
import json
import os
import sys
import tempfile

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa

banner()
base = tempfile.mkdtemp(dir=os.path.dirname(__file__))


def write(fn, snr, cbs_curves, mcs=3):
    t = {"category": {0: {"index": {1: {"MCS": {mcs: {"SNR_db": snr, "CBS": {c: {"BLER": b} for c, b in cbs_curves.items()}}}}}}}}
    with open(fn, "w", encoding="utf-8") as f:
        json.dump(t, f)


def inv_1d(snr, bler, target):
    """Reference: SNR where the piecewise-linear BLER(SNR) curve crosses ``target``
    (first crossing scanning upward in SNR)."""
    for i in range(len(snr) - 1):
        b0, b1 = bler[i], bler[i + 1]
        if (b0 - target) * (b1 - target) <= 0 and b0 != b1:
            return snr[i] + (snr[i + 1] - snr[i]) * (b0 - target) / (b0 - b1)
    return float("nan")


def analyse(label, snr, curves, targets, patch=None):
    fn = os.path.join(base, label.replace(" ", "_") + ".json")
    write(fn, snr, curves)
    orig = PHYAbstraction._get_bler_curves
    if patch is not None:
        PHYAbstraction._get_bler_curves = patch
    try:
        phy = PHYAbstraction(load_bler_tables_from=fn, device="cpu")
    finally:
        PHYAbstraction._get_bler_curves = orig
    tab = phy.snr_table_interp[0, 0, 3].double().numpy()  # [n_cbs_interp, n_bler]
    blers = phy._blers_interp
    print(f"\n===== {label} | curves={curves} | SNR={snr} =====")
    for tgt in targets:
        j = int(np.argmin(np.abs(blers - tgt)))
        col = tab[:, j]
        fin = col[np.isfinite(col)]
        ref = inv_1d(snr, list(curves.values())[0], blers[j])
        uniq = np.unique(np.round(fin, 3))
        print(f"BLER={blers[j]:.2f}: rows={len(col)}, finite={len(fin)}, min={fin.min():.3f}, max={fin.max():.3f}, "
              f"#distinct={len(uniq)}, rows0..3={np.round(col[:4], 3).tolist()} | 1D reference={ref:.3f}")
    # user-visible BLER path (get_bler) for comparison
    gb = [round(phy.get_bler(3, 1, 0, c, 10 ** (s / 10)).item(), 4) for c in (24, 100, 8000) for s in (0.0, 2.5)]
    print("get_bler at cbs (24,100,8000) x snr (0,2.5):", gb)
    return tab


# Case A from the review
snrA = [-5.0, 0.0, 5.0, 10.0, 15.0, 20.0]
blerA = [1.0, 1.0, 0.5, 0.01, 0.0, 0.0]
tA1 = analyse("A single CBS", snrA, {100: blerA}, [0.9, 0.5, 0.1, 0.01])
tA2 = analyse("A single CBS rerun", snrA, {100: blerA}, [0.9])
print("deterministic across runs:", np.array_equal(np.nan_to_num(tA1, nan=-999), np.nan_to_num(tA2, nan=-999)))

# Case B from the review: [1, 0, 0]
analyse("B single CBS", [0.0, 10.0, 20.0], {100: [1.0, 0.0, 0.0]}, [0.01, 0.5])

# Case C: strictly monotone curve (as in repo test) -> constant
analyse("C strictly monotone", [-5.0, 0.0, 5.0, 10.0, 15.0], {100: [1.0, 0.5, 0.1, 1e-2, 1e-3]}, [0.9, 0.05])


# CONTROL: de-duplicate repeated BLER values before griddata (keep largest SNR of the 1-plateau, smallest of 0)
def dedup_patch(self, entry):
    cbs, mat = PHYAbstraction.__dict__["_get_bler_curves_orig"](self, entry)
    return cbs, mat


PHYAbstraction._get_bler_curves_orig = PHYAbstraction._get_bler_curves
# Equivalent control: give the single-CBS file a monotone curve after removing plateau duplicates
analyse("A CONTROL dedup (1@0dB,0.5,0.01,0@15)", [0.0, 5.0, 10.0, 15.0], {100: [1.0, 0.5, 0.01, 0.0]}, [0.9, 0.5, 0.1, 0.01])

# Pre-existing comparison: same repeated-BLER curve given for 2 CBS (multi-CBS path, existed before)
analyse("D two identical CBS", snrA, {100: blerA, 2000: blerA}, [0.9, 0.01])
