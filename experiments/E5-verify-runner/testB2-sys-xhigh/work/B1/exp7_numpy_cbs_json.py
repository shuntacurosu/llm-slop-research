"""id 7: cb_sizes が numpy 配列のとき filename 付き new_bler_table が json.dump で落ち、ファイルが壊れる"""
import os, json, warnings, shutil
import numpy as np, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
print("phy_abstraction from", pa.__file__)
warnings.simplefilter("ignore")
torch.manual_seed(0)
from sionna.phy import config
config.seed = 0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exp7")
os.makedirs(OUT, exist_ok=True)
snr = np.linspace(-5, 25, 5)              # docstring の例
cbs_doc = np.arange(24, 8448, 1000)       # docstring の例
print("type(to_list(cbs_doc)[0]) =", type(pa.to_list(cbs_doc)[0]), " isinstance int:", isinstance(pa.to_list(cbs_doc)[0], int))
print("type(to_list(snr)[0]) =", type(pa.to_list(snr)[0]), " isinstance float:", isinstance(pa.to_list(snr)[0], float))

def describe(path):
    raw = open(path, encoding="utf-8").read()
    try:
        json.loads(raw); ok = True
    except json.JSONDecodeError as e:
        ok = f"JSONDecodeError: {e}"
    print(f"   file size={len(raw)} bytes, valid JSON={ok}")
    print("   tail:", repr(raw[-120:]))
    return raw

# --- 1) write_mode='w' ---
f1 = os.path.join(OUT, "t_w.json")
phy = PHYAbstraction(load_bler_tables_from="")
try:
    phy.new_bler_table(snr, cbs_doc, {"category": {0: {"index": {1: {"MCS": [15]}}}}},
                       filename=f1, max_mc_iter=2, batch_size=10, verbose=False)
    print("1) no exception")
except Exception as e:
    print("1) raised:", type(e).__name__, e)
describe(f1)

# --- 2) write_mode='a' で既存の表を持つファイルに追記 ---
f2 = os.path.join(OUT, "t_a.json")
phy = PHYAbstraction(load_bler_tables_from="")
phy.new_bler_table([0, 20], [50, 100], {"category": {0: {"index": {1: {"MCS": [10]}}}}},
                   filename=f2, max_mc_iter=2, batch_size=10, verbose=False)
before = PHYAbstraction.load_table(f2)
print("2) before append: MCS in file =", list(before["category"][0]["index"][1]["MCS"].keys()), "size", os.path.getsize(f2))
shutil.copy(f2, f2 + ".bak")
try:
    phy.new_bler_table(snr, cbs_doc, {"category": {0: {"index": {1: {"MCS": [15]}}}}},
                       filename=f2, write_mode="a", max_mc_iter=2, batch_size=10, verbose=False)
    print("2) no exception")
except Exception as e:
    print("2) raised:", type(e).__name__, e)
describe(f2)
try:
    PHYAbstraction(load_bler_tables_from=f2)
    print("2) reload ok")
except Exception as e:
    print("2) reload via PHYAbstraction raised:", type(e).__name__, str(e)[:100])
# 例外で抜けたので、内部の表へのマージも行われていないか
print("2) in-memory bler_table MCS keys after failed call:", list(phy.bler_table["category"][0]["index"][1]["MCS"].keys()))

# --- 3) 対照: cb_sizes を Python int のリストにする ---
f3 = os.path.join(OUT, "t_control_list.json")
phy = PHYAbstraction(load_bler_tables_from="")
phy.new_bler_table(snr, [int(c) for c in cbs_doc[:2]], {"category": {0: {"index": {1: {"MCS": [15]}}}}},
                   filename=f3, max_mc_iter=2, batch_size=10, verbose=False)
print("3) control list[int]:"); describe(f3)

# --- 4) 対照: 原因（to_list が np.int64 を残す）だけを monkeypatch で取り除く ---
orig_to_list = pa.to_list
calls = {"n": 0}
def to_list_py(x):
    calls["n"] += 1
    r = orig_to_list(x)
    return None if r is None else [v.item() if isinstance(v, np.generic) else v for v in r]
pa.to_list = to_list_py
f4 = os.path.join(OUT, "t_control_patch.json")
phy = PHYAbstraction(load_bler_tables_from="")
phy.new_bler_table(snr, cbs_doc[:2], {"category": {0: {"index": {1: {"MCS": [15]}}}}},
                   filename=f4, write_mode="w", max_mc_iter=2, batch_size=10, verbose=False)
print("4) patched to_list called", calls["n"], "times;"); describe(f4)
pa.to_list = orig_to_list
