"""Finding 2 (realistic path): valid new (category, index) whose sims all raise RuntimeError."""
import os, sys, tempfile, traceback
import torch
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
banner()
torch.manual_seed(0)
fake = make_fake_sim_ber()
calls = []

def sim_oom_for_table2(channel, ebno_dbs, *a, **k):
    calls.append((channel.num_bits_per_symbol, channel.num_info_bits, round(float(channel.target_coderate), 6)))
    # table 2 (cat 0) MCS 5 -> (mod order, rate) of MCSDecoderNR
    if (channel.num_bits_per_symbol, round(float(channel.target_coderate), 6)) == TARGET:
        raise RuntimeError("CUDA out of memory (simulated)")
    return fake(channel, ebno_dbs)

from sionna.phy.nr.utils import MCSDecoderNR
m, r = MCSDecoderNR(device="cpu")(5, 2, 0)
TARGET = (int(m), round(float(r), 6))
print("target (mod, rate) for (cat0, idx2, MCS5):", TARGET)

tmpd = tempfile.mkdtemp(dir=os.path.dirname(__file__))
own = os.path.join(tmpd, "own.json")
patch_sim_ber(fake)
PHYAbstraction(device="cpu").new_bler_table([0.0, 10.0], [24, 100], {"category": {0: {"index": {1: {"MCS": [3]}}}}}, filename=own, verbose=False)
phy = PHYAbstraction(device="cpu", load_bler_tables_from=own)
patch_sim_ber(sim_oom_for_table2)
fn_new = os.path.join(tmpd, "new.json")
try:
    out = phy.new_bler_table([0.0, 10.0], [24, 100], {"category": {0: {"index": {1: {"MCS": [4]}, 2: {"MCS": [5]}}}}}, filename=fn_new, verbose=False)
    print("returned OK")
except Exception as e:
    print("RAISED:", type(e).__name__, e)
    print("  frames:", [(os.path.basename(f.filename), f.lineno, f.name) for f in traceback.extract_tb(e.__traceback__)[-3:]])
restore_sim_ber()
print("sim calls:", calls)
print("bler_table:", {c: {i: list(v2['MCS']) for i, v2 in v['index'].items()} for c, v in phy.bler_table['category'].items()})
print("interp shape after:", tuple(phy.bler_table_interp.shape))
try:
    print("MCS4 get_bler:", phy.get_bler(4, 1, 0, 24, 1.0).item())
except Exception as e:
    print("MCS4 get_bler RAISED", type(e).__name__, e)
print("file has MCS4:", 4 in PHYAbstraction.load_table(fn_new)['category'][0]['index'][1]['MCS'], " filename appended:", fn_new in phy.bler_table_filenames)
for name, op in [("cbs_interp_min_max_delta setter", lambda: setattr(phy, "cbs_interp_min_max_delta", (24, 8448, 100))),
                 ("bler_interp_delta setter", lambda: setattr(phy, "bler_interp_delta", 0.01))]:
    try:
        op(); print(name, "-> OK")
    except Exception as e:
        print(name, "-> RAISED", type(e).__name__, e)
