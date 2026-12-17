"""Finding 1 (L3 attempt): run the End-to-End_Example tutorial code with
num_ut_per_sector=1 (num_ut == num_bs -> square rx_tx_association).

Usage: python exp_tutorial_e2e.py <direction> <num_ut_per_sector> <num_slots> [compile]
The code cells of the notebook are executed as-is, except for:
  * the parameter cells (direction, num_ut_per_sector, num_slots),
  * plotting cells, which are skipped (matplotlib Agg backend),
  * torch.compile, which is replaced by an identity decorator unless
    'compile' is given (to keep the run short).
Which sionna is used is set by PYTHONPATH (new: src, old: slop-exp/src_old).
"""
import json
import re
import sys
import traceback

import matplotlib
matplotlib.use("Agg")
import torch

direction = sys.argv[1]
nps = int(sys.argv[2])
num_slots = int(sys.argv[3])
use_compile = "compile" in sys.argv[4:]
patch_direction = "patchdir" in sys.argv[4:]

if not use_compile:
    def _identity(fn=None, **kw):
        if fn is None:
            return lambda f: f
        return fn
    torch.compile = _identity

import sionna
import sionna.sys.utils
print("sionna from:", sionna.__file__)
print("get_pathloss from:", sionna.sys.utils.__file__)
print(f"direction={direction} num_ut_per_sector={nps} num_slots={num_slots} "
      f"compile={use_compile}")

NB = "D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/tutorials/sys/End-to-End_Example.ipynb"
cells = json.load(open(NB, encoding="utf-8"))["cells"]
src = {i: "".join(c["source"]) for i, c in enumerate(cells)
       if c["cell_type"] == "code"}

g = {"__name__": "__main__"}
order = [4, 5, 8, 10, 12, 14, 16, 18, 20, 21, 22, 24, 29, 31, 33]
for i in order:
    code = src[i]
    if i == 20:
        code = re.sub(r"direction = 'downlink'", f"direction = {direction!r}", code)
        code = re.sub(r"num_ut_per_sector = 10", f"num_ut_per_sector = {nps}", code)
        assert f"num_ut_per_sector = {nps}" in code
    if i == 29:
        code = code.replace("num_slots = 1000", f"num_slots = {num_slots}")
        assert f"num_slots = {num_slots}" in code
    try:
        exec(compile(code, f"<cell {i}>", "exec"), g)
    except Exception:
        print(f"*** cell {i} raised:")
        traceback.print_exc(limit=-4)
        sys.exit(1)
    if i == 5 and patch_direction:
        import functools
        g["get_pathloss"] = functools.partial(g["get_pathloss"], direction=direction)
        print("control: tutorial's get_pathloss now passes direction=", direction)
    if i == 5 and "oldpc" in sys.argv[4:]:
        sys.path.insert(0, "D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/slop-exp")
        from common import load_old
        _old_pc = load_old("power_control")
        g["downlink_fair_power_control"] = _old_pc.downlink_fair_power_control
        print("control: tutorial uses OLD downlink_fair_power_control from", _old_pc.__file__)
    if i == 24:
        s = g["sls"]
        print("num_bs", s.num_bs, "num_ut", s.num_ut,
              "rx_tx_association shape", tuple(s._rx_tx_association.shape))

ra = g["results_avg"]
import numpy as np
for k, v in ra.items():
    print(f"{k:>24s}: mean={np.nanmean(v):.4g}  n={v.size}")
import os
if os.environ.get("SAVE_NPZ"):
    d = {k: np.asarray(v) for k, v in ra.items()}
    d.update({"hist_" + k: np.asarray(v) for k, v in g["hist"].items()})
    np.savez(os.environ["SAVE_NPZ"], **d)
    print("saved", os.environ["SAVE_NPZ"])
print("FINISHED")
