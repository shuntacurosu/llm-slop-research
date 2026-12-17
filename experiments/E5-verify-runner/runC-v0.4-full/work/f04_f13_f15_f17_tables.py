"""Findings 4, 13, 15, 17: BLER-table handling in PHYAbstraction (real new_bler_table runs, tiny MC budget)."""
import json, os, time, warnings, copy
import numpy as np, torch
from common import header
from sionna.sys import PHYAbstraction
from sionna.phy import config
header(PHYAbstraction)
config.seed = 7
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen")
os.makedirs(OUT, exist_ok=True)
SNR = [0.0, 5.0, 10.0, 15.0]
kw = dict(batch_size=20, max_mc_iter=2, early_stop=False, verbose=False)

# -------------------- Finding 4 --------------------
pa = PHYAbstraction()
print("[F4] interp tensor shape before:", tuple(pa.bler_table_interp.shape))
b_before = pa.get_bler(5, 2, 0, 24, torch.tensor([10.0 ** 1.5]))  # cat0 (PUSCH), table2, MCS5: not in default tables
print("[F4] get_bler(cat0,t2,MCS5,cbs24,15dB) before:", b_before.item())
# Reviewer's own example (cat1, t3, MCS5): simulation itself fails (coderate < 1/5), so no table is produced
r_rev = pa.new_bler_table(SNR, [24], {"category": {1: {"index": {3: {"MCS": [5]}}}}}, **kw)
print("[F4] reviewer example cat1/t3/MCS5 -> new table:", r_rev)
t0 = time.time()
new = pa.new_bler_table(SNR, [24, 100], {"category": {0: {"index": {2: {"MCS": [5]}}}}}, **kw)
print(f"[F4] new_bler_table done in {time.time()-t0:.1f}s; new table BLER:", new["category"][0]["index"][2]["MCS"][5]["CBS"][24]["BLER"])
print("[F4] MCS5 present in pa.bler_table now?", 5 in pa.bler_table["category"][0]["index"][2]["MCS"])
b_after = pa.get_bler(5, 2, 0, 24, torch.tensor([10.0 ** 1.5]))
print("[F4] get_bler after new_bler_table:", b_after.item())
nb, harq, se, tb, bl = pa(torch.tensor([5]), sinr_eff=torch.tensor([10.0 ** 1.5]), num_allocated_re=torch.tensor([300]), mcs_table_index=2, mcs_category=0)
print("[F4] PHYAbstraction call (MCS5,t2,cat0) after: harq", harq.tolist(), "tbler", tb.tolist())
from sionna.phy.nr.utils import MCSDecoderNR
dec = MCSDecoderNR()
for cat, tab in [(0, 3), (0, 4), (1, 5), (2, 1)]:
    try:
        dec(torch.tensor([5]), torch.tensor([tab]), torch.tensor([cat]), check_index_validity=True); print(f"[F4] MCSDecoderNR accepts cat{cat}/table{tab}")
    except Exception as e:
        print(f"[F4] MCSDecoderNR rejects cat{cat}/table{tab}:", type(e).__name__, str(e)[:80])
# Note: with a single-CBS table, re-interpolation (what the proposed fix would do) raises QhullError
pa_single = PHYAbstraction()
pa_single.new_bler_table(SNR, [24], {"category": {0: {"index": {2: {"MCS": [6]}}}}}, **kw)
try:
    pa_single._interpolate_bler(); print("[F4-fixnote] _interpolate_bler with single-CBS MCS6 OK")
    pa_single._interpolate_snr(); print("[F4-fixnote] _interpolate_snr with single-CBS MCS6 OK")
except Exception as e:
    print("[F4-fixnote] re-interpolation with single-CBS table raised", type(e).__name__)
# Control: re-trigger interpolation (documented grid setter) -> table becomes effective
pa.cbs_interp_min_max_delta = pa.cbs_interp_min_max_delta
pa.snr_db_interp_min_max_delta = pa.snr_db_interp_min_max_delta
b_ctrl = pa.get_bler(5, 2, 0, 24, torch.tensor([10.0 ** 1.5]))
print("[F4-control] after re-setting interp grids, get_bler:", b_ctrl.item(), "interp shape", tuple(pa.bler_table_interp.shape))
# Setter path: replace tables with a file in which PUSCH t1 MCS15 BLER is forced to 1.0 everywhere
tab = PHYAbstraction.load_table(pa.bler_table_filenames[0])
tab_mod = copy.deepcopy(tab)
m15 = tab_mod["category"][0]["index"][1]["MCS"][15]
m15["SNR_db"] = [x + 10.0 for x in m15["SNR_db"]]  # shift the whole BLER curve by +10 dB
fmod = os.path.join(OUT, "pusch_t1_mcs15_shift10dB.json")
json.dump(tab_mod, open(fmod, "w"), indent=1)
pa4 = PHYAbstraction()
before = pa4.get_bler(15, 1, 0, 1000, torch.tensor([10.0 ** 1.0])).item()
pa4.bler_table_filenames = [fmod]
after = pa4.get_bler(15, 1, 0, 1000, torch.tensor([10.0 ** 1.0])).item()
print(f"[F4] setter path: new file shifts MCS15 curve by +10 dB; get_bler(MCS15,10dB) before={before:.3e} after-setter={after:.3e}")
print("[F4] setter path: pa4.bler_table MCS15 SNR_db[0] =", pa4.bler_table["category"][0]["index"][1]["MCS"][15]["SNR_db"][0])
pa5 = PHYAbstraction(load_bler_tables_from=[fmod])
print(f"[F4-control] same file at construction: get_bler(MCS15,10dB)={pa5.get_bler(15, 1, 0, 1000, torch.tensor([10.0])).item():.3e}")
pa_t3 = PHYAbstraction()
pa_t3.new_bler_table(SNR, [24, 100], {"category": {0: {"index": {3: {"MCS": [10]}}}}}, **kw)
print("[F4] new (cat0, table3) merged:", 3 in pa_t3.bler_table["category"][0]["index"], "-> get_bler:", pa_t3.get_bler(10, 3, 0, 24, torch.tensor([10.0])).item())

# -------------------- Finding 17 --------------------
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    pa6 = PHYAbstraction(load_bler_tables_from=os.path.join(OUT, "does_not_exist.json"))
print("[F17] warnings:", [str(x.message)[:70] for x in w])
print("[F17] bler_table:", dict(pa6.bler_table), "== {} ?", pa6.bler_table == {}, "interp shape", tuple(pa6.bler_table_interp.shape))
from sionna.sys import InnerLoopLinkAdaptation
try:
    print("[F17] ILLA ->", InnerLoopLinkAdaptation(pa6)(sinr_eff=torch.tensor([10.0]), num_allocated_re=torch.tensor([100])))
except Exception as e:
    print("[F17] ILLA raised", type(e).__name__, str(e)[:120])
try:
    print("[F17] get_bler ->", pa6.get_bler(5, 1, 0, 24, torch.tensor([10.0])))
except Exception as e:
    print("[F17] get_bler raised", type(e).__name__, str(e)[:120])

# -------------------- Finding 15 --------------------
f15 = os.path.join(OUT, "f15_append.json")
if os.path.exists(f15): os.remove(f15)
pa7 = PHYAbstraction()
pa7.new_bler_table(SNR, [24, 1024], {"category": {0: {"index": {1: {"MCS": [15]}}}}}, filename=f15, write_mode="w", **kw)
print("[F15] run1 file CBS keys:", list(json.load(open(f15))["category"]["0"]["index"]["1"]["MCS"]["15"]["CBS"].keys()))
pa8 = PHYAbstraction()
pa8.new_bler_table(SNR, [2048], {"category": {0: {"index": {1: {"MCS": [15]}}}}}, filename=f15, write_mode="a", **kw)
print("[F15] run2 (append, same SNR grid, cbs [2048]) file CBS keys:", list(json.load(open(f15))["category"]["0"]["index"]["1"]["MCS"]["15"]["CBS"].keys()))
print("[F15] run2 in-memory pa8.bler_table MCS15 CBS keys:", list(pa8.bler_table["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))
# control: append a *different* MCS keeps MCS15 intact
pa9 = PHYAbstraction()
pa9.new_bler_table(SNR, [24], {"category": {0: {"index": {1: {"MCS": [16]}}}}}, filename=f15, write_mode="a", **kw)
d = json.load(open(f15))["category"]["0"]["index"]["1"]["MCS"]
print("[F15-control] append different MCS 16 -> file MCS keys:", list(d.keys()), "MCS15 CBS:", list(d["15"]["CBS"].keys()))

# -------------------- Finding 13 --------------------
f13 = os.path.join(OUT, "f13_append.json")
if os.path.exists(f13): os.remove(f13)
pa10 = PHYAbstraction()
pa10.new_bler_table(SNR, [24], {"category": {0: {"index": {1: {"MCS": [14]}}}}}, filename=f13, write_mode="w", **kw)
size1 = os.path.getsize(f13)
print("[F13] stored file after run1:", size1, "bytes; valid JSON MCS keys:", list(json.load(open(f13))["category"]["0"]["index"]["1"]["MCS"].keys()))
cbs_np = np.arange(24, 2100, 1000)  # docstring style: np.arange
print("[F13] cb_sizes element type:", type(cbs_np[0]), "isinstance int:", isinstance(cbs_np[0], int))
try:
    pa11 = PHYAbstraction()
    pa11.new_bler_table(SNR, cbs_np, {"category": {0: {"index": {1: {"MCS": [15]}}}}}, filename=f13, write_mode="a", **kw)
    print("[F13] no exception")
except Exception as e:
    print("[F13] new_bler_table raised", type(e).__name__, e)
size2 = os.path.getsize(f13)
txt = open(f13).read()
try:
    json.loads(txt); print("[F13] file still valid JSON, size", size2)
except Exception as e:
    print(f"[F13] file now {size2} bytes, invalid JSON: {type(e).__name__}: {str(e)[:80]}")
    print("[F13] tail of file:", repr(txt[-80:]))
try:
    PHYAbstraction(load_bler_tables_from=[f13])
except Exception as e:
    print("[F13] loading file afterwards raised", type(e).__name__, str(e)[:100])
# docstring example without filename: no exception
pa12 = PHYAbstraction()
r = pa12.new_bler_table(SNR, cbs_np, {"category": {0: {"index": {1: {"MCS": [15]}}}}}, **kw)
print("[F13-control] same np.arange cb_sizes without filename: OK, CBS keys", list(r["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))
# control: python ints with filename -> no error
f13b = os.path.join(OUT, "f13_ints.json")
pa13 = PHYAbstraction()
pa13.new_bler_table(SNR, [int(x) for x in cbs_np], {"category": {0: {"index": {1: {"MCS": [15]}}}}}, filename=f13b, write_mode="w", **kw)
print("[F13-control] python-int cb_sizes with filename: file valid, CBS keys", list(json.load(open(f13b))["category"]["0"]["index"]["1"]["MCS"]["15"]["CBS"].keys()))
