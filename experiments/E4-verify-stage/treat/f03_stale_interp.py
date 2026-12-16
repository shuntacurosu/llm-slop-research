"""Finding 3: bler_table_filenames setter / new_bler_table do not refresh the
interpolated tables used by call(), get_bler(), ILLA/OLLA."""
import json, os, warnings, torch, numpy as np
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
from sionna.phy import config

print("phy_abstraction from:", pa.__file__)
here = os.path.dirname(os.path.abspath(__file__))
src_tab = os.path.join(os.path.dirname(pa.__file__), "bler_tables", "PUSCH_table1.json")
my = os.path.join(here, "f03_my_tables.json")
d = json.load(open(src_tab))
for mcs, e in d["category"]["0"]["index"]["1"]["MCS"].items():
    e["SNR_db"] = [s + 10.0 for s in e["SNR_db"]]   # curves 10 dB worse
json.dump(d, open(my, "w"))

sinr_eff = torch.tensor([db for db in (5.0, 10.0, 15.0, 20.0)]).pow(1).mul(0).add(
    torch.tensor([5.0, 10.0, 15.0, 20.0])).div(10).exp2().mul(0)  # placeholder (overwritten)
sinr_eff = 10 ** (torch.tensor([5.0, 10.0, 15.0, 20.0]) / 10)
nre = torch.full((4,), 1000, dtype=torch.int32)
mcs = torch.full((4,), 15, dtype=torch.int32)


def outputs(phy):
    config.seed = 0
    _, harq, _, tbler, bler = phy(mcs, sinr_eff=sinr_eff.to(phy.device), num_allocated_re=nre.to(phy.device),
                                  mcs_table_index=1, mcs_category=0)
    illa = InnerLoopLinkAdaptation(phy, bler_target=0.1)
    m = illa(sinr_eff=sinr_eff.to(phy.device), num_allocated_re=nre.to(phy.device), mcs_table_index=1, mcs_category=0)
    return bler.cpu().numpy().round(4), m.cpu().numpy()


fresh = PHYAbstraction(load_bler_tables_from=my)
print("fresh PHYAbstraction(load_bler_tables_from=my): BLER(MCS15) =", *outputs(fresh)[0], "; ILLA MCS =", outputs(fresh)[1])

phy = PHYAbstraction()
print("default PHYAbstraction():                       BLER(MCS15) =", *outputs(phy)[0], "; ILLA MCS =", outputs(phy)[1])
phy.bler_table_filenames = my
print("after setter: bler_table SNR_db[MCS15][0] =", phy.bler_table["category"][0]["index"][1]["MCS"][15]["SNR_db"][0],
      "; categories in bler_table:", list(phy.bler_table["category"].keys()))
print("after setter:                                    BLER(MCS15) =", *outputs(phy)[0], "; ILLA MCS =", outputs(phy)[1])
print("  bler_table_interp shape:", tuple(phy.bler_table_interp.shape), " vs fresh:", tuple(fresh.bler_table_interp.shape))
# control: re-interpolate explicitly
phy._interpolate_bler(); phy._interpolate_snr()
print("control (after _interpolate_bler/_snr):          BLER(MCS15) =", *outputs(phy)[0], "; ILLA MCS =", outputs(phy)[1])

# --- new_bler_table path (docstring example style, small MC) ---
print("\n== new_bler_table path")
phy = PHYAbstraction()
interp_before = phy.bler_table_interp.clone()
cbs_before = sorted(phy.bler_table["category"][0]["index"][1]["MCS"][15]["CBS"].keys())
config.seed = 1
new = phy.new_bler_table(np.linspace(-5, 25, 4), [500], {"category": {0: {"index": {1: {"MCS": [15]}}}}},
                         batch_size=20, max_mc_iter=2, early_stop=False, verbose=False)
print("simulated BLER for MCS15/CBS500:", new["category"][0]["index"][1]["MCS"][15])
print("bler_table MCS15 CBS keys before:", cbs_before, " after:",
      sorted(phy.bler_table["category"][0]["index"][1]["MCS"][15]["CBS"].keys()),
      " SNR_db after:", phy.bler_table["category"][0]["index"][1]["MCS"][15]["SNR_db"])
print("bler_table_interp unchanged after new_bler_table:", torch.equal(interp_before, phy.bler_table_interp))
b_stale = phy.get_bler(15, 1, 0, 500, 10 ** (torch.tensor([5.0, 15.0, 25.0]) / 10))
phy._interpolate_bler()
b_fresh = phy.get_bler(15, 1, 0, 500, 10 ** (torch.tensor([5.0, 15.0, 25.0]) / 10))
print("get_bler(MCS15, CBS500, SINR 5/15/25 dB): stale", b_stale.cpu().numpy().round(4),
      " after manual _interpolate_bler", b_fresh.cpu().numpy().round(4))
