"""id 15: new_bler_table が空の {'MCS': {}} を残し、読み込み・グリッド設定で max() が落ちる"""
import os, json, warnings
import numpy as np, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
print("phy_abstraction from", pa.__file__)
warnings.simplefilter("ignore"); torch.manual_seed(0)
from sionna.phy import config
config.seed = 0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exp15"); os.makedirs(OUT, exist_ok=True)

def run(tag, sim_set, base):
    f = os.path.join(OUT, f"{tag}.json")
    phy = PHYAbstraction(load_bler_tables_from=base)
    new = phy.new_bler_table([0, 10, 20], [50, 100], sim_set, filename=f, max_mc_iter=2, batch_size=10, verbose=False)
    print(f"[{tag}] returned table index entries:",
          {ti: list(v["MCS"].keys()) for ti, v in new["category"][0]["index"].items()})
    on_file = PHYAbstraction.load_table(f)
    print(f"[{tag}] file index entries:", {ti: list(v["MCS"].keys()) for ti, v in on_file["category"][0]["index"].items()})
    try:
        PHYAbstraction(load_bler_tables_from=f)
        print(f"[{tag}] reload: OK")
    except Exception as e:
        print(f"[{tag}] reload raised: {type(e).__name__}: {e}")
    try:
        phy.snr_db_interp_min_max_delta = (-5, 30.01, 0.2)
        print(f"[{tag}] grid setter on original object: OK")
    except Exception as e:
        print(f"[{tag}] grid setter on original object raised: {type(e).__name__}: {e}")
    return f

# (a) レビューの例: MCS 99 (不正) が table 2 に、MCS 10 が table 1 に
fa = run("a_review_example", {"category": {0: {"index": {2: {"MCS": [99]}, 1: {"MCS": [10]}}}}}, "")
# (b) より自然な誤り: PUSCH table 2 に MCS 28 (table 2 は 0..27 が有効)
fb = run("b_pusch_t2_mcs28", {"category": {0: {"index": {1: {"MCS": [10]}, 2: {"MCS": [28]}}}}}, "")
# (c) 既定の表を持つオブジェクトでの (b): table 2 が既にあるので元オブジェクトは壊れないか
fc = run("c_default_base", {"category": {0: {"index": {1: {"MCS": [10]}, 2: {"MCS": [28]}}}}}, "default")

# 対照: 空のプレースホルダを取り除けば読み込めるか（原因の除去）
t = PHYAbstraction.load_table(fa)
for cat in list(t["category"]):
    for ti in list(t["category"][cat]["index"]):
        if not t["category"][cat]["index"][ti]["MCS"]:
            del t["category"][cat]["index"][ti]
fctl = os.path.join(OUT, "a_control_stripped.json")
json.dump(t, open(fctl, "w"))
phy = PHYAbstraction(load_bler_tables_from=fctl)
nb, harq, _, tbler, bler = phy(torch.tensor([[10]], dtype=torch.int32), sinr_eff=torch.tensor([[100.]]),
                               num_allocated_re=torch.tensor([[500]], dtype=torch.int32))
print("[control stripped] reload OK; call MCS10@20dB bler", bler.tolist(), "harq", harq.tolist())
