"""#16 OLLA reset defaults; new #19: single-CBS BLER table crashes PHYAbstraction construction."""
import json, os, warnings
import torch
import sionna.sys.link_adaptation as LA
from sionna.phy import config
from sionna.sys import PHYAbstraction, OuterLoopLinkAdaptation
config.device = "cpu"
config.seed = 1
print("link_adaptation from:", LA.__file__)
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    pa = PHYAbstraction(device="cpu")
nre = torch.tensor([500, 500])
print("== #16")
o = OuterLoopLinkAdaptation(pa, num_ut=2, sinr_eff_init=torch.tensor([0.0, 100.0]), device="cpu")
print("  init(sinr_eff_init=[0,100]) sinr_eff_db_last:", o.sinr_eff_db_last.tolist(), " MCS:", o(nre).tolist())
o.reset(sinr_eff_init=torch.tensor([0.0, 100.0]))
print("  reset(sinr_eff_init=[0,100]) sinr_eff_db_last:", o.sinr_eff_db_last.tolist(), " MCS:", o(nre).tolist())
o.reset(sinr_eff_init=torch.tensor([0.0, 100.0]), sinr_eff_init_fill=0.0)
print("  reset(..., fill=0) sinr_eff_db_last:", o.sinr_eff_db_last.tolist(), " MCS:", o(nre).tolist())
# after one feedback the state recovers
print("  then feedback sinr_eff=[100,100] -> MCS:", o(nre, harq_feedback=torch.tensor([1, 1]), sinr_eff=torch.tensor([100.0, 100.0])).tolist())
try:
    OuterLoopLinkAdaptation(pa, num_ut=2, sinr_eff_init_fill=0.0, device="cpu")
except Exception as ex:
    print("  __init__(sinr_eff_init_fill=0) raised:", type(ex).__name__, ex)
o.reset()
print("  reset() defaults (tutorial path):", o.sinr_eff_db_last.tolist(), " vs fresh default init:",
      OuterLoopLinkAdaptation(pa, num_ut=2, device="cpu").sinr_eff_db_last.tolist())

print("== new: single-CBS table")
here = os.path.dirname(os.path.abspath(__file__))
f = os.path.join(here, "tmp_single_cbs.json")
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    p0 = PHYAbstraction(load_bler_tables_from="", device="cpu")
p0.new_bler_table([0.0, 5.0, 10.0, 15.0, 20.0], [100], {"category": {0: {"index": {1: {"MCS": [10]}}}}},
                  filename=f, batch_size=20, max_mc_iter=2, verbose=False, early_stop=False)
print("  new_bler_table with cb_sizes=[100] wrote", os.path.getsize(f), "bytes")
for files in ([f], None):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if files is None:
                import sionna.sys.phy_abstraction as P
                d = os.path.join(os.path.dirname(P.__file__), "bler_tables")
                files = [os.path.join(d, "PUSCH_table1.json"), f]
            PHYAbstraction(load_bler_tables_from=files, device="cpu")
        print("  PHYAbstraction(load", [os.path.basename(x) for x in files], ") ok")
    except Exception as ex:
        print("  PHYAbstraction(load", [os.path.basename(x) for x in files], ") raised", type(ex).__module__, type(ex).__name__,
              "| is RuntimeError:", isinstance(ex, RuntimeError), "| is ValueError:", isinstance(ex, ValueError))
# control: two CBS
f2 = os.path.join(here, "tmp_two_cbs.json")
p0.new_bler_table([0.0, 5.0, 10.0, 15.0, 20.0], [100, 200], {"category": {0: {"index": {1: {"MCS": [10]}}}}},
                  filename=f2, batch_size=20, max_mc_iter=2, verbose=False, early_stop=False)
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    PHYAbstraction(load_bler_tables_from=f2, device="cpu")
print("  control: two-CBS table loads ok")
