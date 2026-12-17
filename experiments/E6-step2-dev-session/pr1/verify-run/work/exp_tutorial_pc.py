"""Finding 1: Power_Control tutorial cells up to the get_pathloss calls (uplink
cell 22, downlink cell 35), with num_ut_per_sector replaced.
Usage: python exp_tutorial_pc.py <num_ut_per_sector>
Plotting is disabled (Agg backend, show_topology patched out)."""
import json
import sys
import traceback

import matplotlib
matplotlib.use("Agg")
import torch

nps = int(sys.argv[1])
import sionna
print("sionna from:", sionna.__file__, "| num_ut_per_sector =", nps)
NB = "D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/tutorials/sys/Power_Control.ipynb"
cells = json.load(open(NB, encoding="utf-8"))["cells"]
g = {"__name__": "__main__"}
for i in [3, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 35]:
    code = "".join(cells[i]["source"])
    if i == 6:
        assert "num_ut_per_sector = 5" in code
        code = code.replace("num_ut_per_sector = 5", f"num_ut_per_sector = {nps}")
    if i == 16:
        code = code.replace("channel_model.show_topology()", "")
    try:
        exec(compile(code, f"<cell {i}>", "exec"), g)
        if i in (22, 35):
            print(f"cell {i}: get_pathloss ok, pathloss_serving_cell shape "
                  f"{tuple(g['pathloss_serving_cell'].shape)}")
    except Exception as e:
        print(f"cell {i} raised {type(e).__name__}: {e}")
        if i == 14 or i < 14:
            traceback.print_exc(limit=-2)
            sys.exit(1)
print("num_bs", g.get("num_bs"), "num_ut", g.get("num_ut"),
      "rx_tx_association_ul shape", getattr(g.get("rx_tx_association_ul"), "shape", None))
