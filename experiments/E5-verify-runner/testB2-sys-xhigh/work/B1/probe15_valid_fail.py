"""id 15 補足: 有効な MCS・CBS でもシミュレーションが ValueError/RuntimeError で失敗する組があるか（契約内の到達性）"""
import warnings, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
print("phy_abstraction from", pa.__file__)
warnings.simplefilter("ignore"); torch.manual_seed(0)
from sionna.phy import config
config.seed = 0
logs = []
for cat, ti, mcs_list in [(0, 1, [0, 27, 28]), (1, 4, [26]), (1, 3, [0])]:
    for cbs in [24, 8448]:
        phy = PHYAbstraction(load_bler_tables_from="")
        import builtins
        out = []
        orig_print = builtins.print
        builtins.print = lambda *a, **k: out.append(" ".join(map(str, a)))
        try:
            new = phy.new_bler_table([10, 20], [cbs], {"category": {cat: {"index": {ti: {"MCS": mcs_list}}}}},
                                     max_mc_iter=1, batch_size=4, verbose=True)
        finally:
            builtins.print = orig_print
        fails = [l.strip().splitlines()[0:3] for l in out if "failed" in l or "Invalid" in l]
        print(cat, ti, cbs, "MCS done:", list(new["category"][cat]["index"][ti]["MCS"].keys()), "fails:", fails)
