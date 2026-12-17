"""id 4: new_bler_table / bler_table_filenames setter が補間テーブルを更新しないことの検証"""
import os, json, copy, warnings
import numpy as np, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation
print("phy_abstraction from", pa.__file__)
warnings.simplefilter("ignore")
torch.manual_seed(0); np.random.seed(0)
from sionna.phy import config
config.seed = 0
OUT = os.path.dirname(os.path.abspath(__file__))

SIM_SET = {"category": {0: {"index": {1: {"MCS": [28]}}}}}   # PUSCH table1 MCS28: 既定テーブルに無い（valid MCS）
SNR = [10, 20, 30]
CBS = [100, 500]

def user_view(phy, tag):
    sinr_eff = torch.full([1, 4], 1000.0)          # 30 dB
    nre = torch.full([1, 4], 1000, dtype=torch.int32)
    mcs = torch.full([1, 4], 28, dtype=torch.int32)
    harqs = []
    for _ in range(5):
        nb, harq, _, tbler, bler = phy(mcs, sinr_eff=sinr_eff, num_allocated_re=nre,
                                       mcs_table_index=1, mcs_category=0)
        harqs.append(harq.flatten().tolist())
    illa = InnerLoopLinkAdaptation(phy, bler_target=0.1)
    m = illa(sinr_eff=sinr_eff, num_allocated_re=nre, mcs_table_index=1, mcs_category=0)
    olla = OuterLoopLinkAdaptation(phy, num_ut=4, batch_size=1, bler_target=0.1)
    mo = olla(num_allocated_re=nre, sinr_eff=sinr_eff, mcs_table_index=1, mcs_category=0)
    print(f"[{tag}] MCS28@30dB: bler={bler.flatten().tolist()} tbler={tbler.flatten().tolist()}")
    print(f"[{tag}]   harq x5 = {harqs}  num_decoded_bits={nb.flatten().tolist()}")
    print(f"[{tag}]   ILLA MCS = {m.flatten().tolist()}  OLLA MCS = {mo.flatten().tolist()}")

# ---------- 4a: 既定テーブル + new_bler_table で新しい MCS を追加 ----------
print("\n=== 4a: default tables + new_bler_table(PUSCH t1 MCS28) ===")
phy = PHYAbstraction()
print("interp shape:", tuple(phy.bler_table_interp.shape))
print("MCS28 in bler_table before:", 28 in phy.bler_table["category"][0]["index"][1]["MCS"])
interp_before = phy.bler_table_interp.clone()
new = phy.new_bler_table(SNR, CBS, SIM_SET, max_mc_iter=5, batch_size=20, verbose=False)
print("new table BLER:", {c: v["BLER"] for c, v in new["category"][0]["index"][1]["MCS"][28]["CBS"].items()})
print("MCS28 in bler_table after merge:", 28 in phy.bler_table["category"][0]["index"][1]["MCS"])
print("interp tensor identical object/values after new_bler_table:",
      torch.equal(interp_before, phy.bler_table_interp))
print("interp[0,0,28] all inf:", bool(torch.isinf(phy.bler_table_interp[0, 0, 28]).all()))
user_view(phy, "4a stale")
# 対照: 修正案（再補間）を適用
phy._interpolate_bler(); phy._interpolate_snr()
print("after re-interp: interp[0,0,28] all inf:", bool(torch.isinf(phy.bler_table_interp[0, 0, 28]).all()))
user_view(phy, "4a control(re-interp)")

# ---------- 4b: load_bler_tables_from='' + new_bler_table -> call ----------
print("\n=== 4b: load_bler_tables_from='' + new_bler_table -> call ===")
phy2 = PHYAbstraction(load_bler_tables_from="")
phy2.new_bler_table(SNR, CBS, SIM_SET, max_mc_iter=5, batch_size=20, verbose=False)
print("bler_table categories:", list(phy2.bler_table["category"].keys()), "interp shape:", tuple(phy2.bler_table_interp.shape))
try:
    out = phy2(torch.tensor([[28]], dtype=torch.int32), sinr_eff=torch.tensor([[1000.]]),
               num_allocated_re=torch.tensor([[1000]], dtype=torch.int32))
    print("call ok:", out)
except Exception as e:
    print("call raised:", type(e).__name__, e)
phy2._interpolate_bler(); phy2._interpolate_snr()
nb, harq, _, tbler, bler = phy2(torch.tensor([[28]], dtype=torch.int32), sinr_eff=torch.tensor([[1000.]]),
                                num_allocated_re=torch.tensor([[1000]], dtype=torch.int32))
print("control(re-interp) call ok: bler", bler.tolist(), "harq", harq.tolist(), "interp shape", tuple(phy2.bler_table_interp.shape))

# ---------- 4c: bler_table_filenames setter ----------
print("\n=== 4c: bler_table_filenames setter ===")
pusch1 = os.path.join(os.path.dirname(pa.__file__), "bler_tables", "PUSCH_table1.json")
# (i) 空から setter で既定ファイルを読み込む
phy3 = PHYAbstraction(load_bler_tables_from="")
phy3.bler_table_filenames = [pusch1]
print("(i) categories:", list(phy3.bler_table["category"].keys()), "interp shape:", tuple(phy3.bler_table_interp.shape))
try:
    out = phy3(torch.tensor([[10]], dtype=torch.int32), sinr_eff=torch.tensor([[100.]]),
               num_allocated_re=torch.tensor([[1000]], dtype=torch.int32))
    print("(i) call ok", out)
except Exception as e:
    print("(i) call raised:", type(e).__name__, e)
# (ii) 既定から、BLER を書き換えたコピーへ setter で切り替える
tab = PHYAbstraction.load_table(pusch1)
mod = copy.deepcopy(tab)
for cbs, d in mod["category"][0]["index"][1]["MCS"][10]["CBS"].items():
    d["BLER"] = [0.5 + 0.5 * b for b in d["BLER"]]   # MCS10 の BLER を 0.5 以上に持ち上げた表
modfile = os.path.join(OUT, "pusch1_mcs10_bler_raised.json")
with open(modfile, "w") as f: json.dump(mod, f)
phy4 = PHYAbstraction()
args = (torch.tensor([[10]], dtype=torch.int32),)
kw = dict(sinr_eff=torch.tensor([[1000.]]), num_allocated_re=torch.tensor([[1000]], dtype=torch.int32))
_, _, _, _, b0 = phy4(*args, **kw)
phy4.bler_table_filenames = [modfile]
print("(ii) bler_table now: MCS10 BLER row =", phy4.bler_table["category"][0]["index"][1]["MCS"][10]["CBS"][list(phy4.bler_table["category"][0]["index"][1]["MCS"][10]["CBS"])[0]]["BLER"][:5],
      "categories:", list(phy4.bler_table["category"].keys()))
_, harq, _, _, b1 = phy4(*args, **kw)
print("(ii) get_bler MCS10@30dB before setter:", b0.tolist(), "after setter (stale):", b1.tolist(), "harq:", harq.tolist())
_, _, _, _, bc1 = phy4(torch.tensor([[10]], dtype=torch.int32), mcs_category=1, **kw)
print("(ii) category 1 no longer in bler_table, but call with mcs_category=1 returns bler", bc1.tolist())
phy4._interpolate_bler(); phy4._interpolate_snr()
_, harq, _, _, b2 = phy4(*args, **kw)
print("(ii) control(re-interp): bler", b2.tolist(), "harq", harq.tolist())
