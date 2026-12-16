
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import os, json, shutil, warnings
from sionna.sys import PHYAbstraction
warnings.simplefilter("ignore", RuntimeWarning)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out4"); shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
dev = "cpu"
phy = PHYAbstraction(device=dev)
files = list(phy.bler_table_filenames)
pusch1 = [f for f in files if f.endswith("PUSCH_table1.json")][0]
snrs = torch.arange(-5.0, 25.0, 0.5)
b = phy.get_bler(10, 1, 0, 1000, 10 ** (snrs / 10))
i = int(((b - 0.5).abs()).argmin()); snr_db = float(snrs[i])
q = lambda p: float(p.get_bler(10, 1, 0, 1000, torch.tensor(10 ** (snr_db / 10))))
call = lambda p: p(torch.tensor([10]), sinr_eff=torch.tensor([10 ** (snr_db / 10)]), num_allocated_re=torch.tensor([1000]), mcs_table_index=1, mcs_category=0)[3].tolist()
print(f"query: cat0/table1/MCS10/CBS1000 at {snr_db} dB; default BLER = {q(phy):.4f}; default tbler = {call(phy)}")

# (a) same shape, different values: shift MCS10 curves by +3 dB
d = json.load(open(pusch1))
m = d["category"]["0"]["index"]["1"]["MCS"]["10"]
m["SNR_db"] = [s + 3.0 for s in m["SNR_db"]]
mod = os.path.join(OUT, "PUSCH_table1_mcs10_shift3dB.json"); json.dump(d, open(mod, "w"))
modlist = [mod if f == pusch1 else f for f in files]
shape0 = tuple(phy.bler_table_interp.shape); interp0 = phy.bler_table_interp.clone()
phy.bler_table_filenames = modlist
print(f"(a) after reassigning bler_table_filenames: bler_table MCS10 SNR_db[:3] = {phy.bler_table['category'][0]['index'][1]['MCS'][10]['SNR_db'][:3]} (default {json.load(open(pusch1))['category']['0']['index']['1']['MCS']['10']['SNR_db'][:3]})")
print(f"    bler_table_interp unchanged: {torch.equal(interp0, phy.bler_table_interp)}; get_bler = {q(phy):.4f}; phy(...) tbler = {call(phy)}")
fresh = PHYAbstraction(load_bler_tables_from=modlist, device=dev)
print(f"    [control A] fresh PHYAbstraction(load_bler_tables_from=modified): get_bler = {q(fresh):.4f}; tbler = {call(fresh)}")
phy._interpolate_bler(); phy._interpolate_snr()
print(f"    [control B] same object after _interpolate_bler/_interpolate_snr: get_bler = {q(phy):.4f}; tbler = {call(phy)}")

# (b) shape change
small = PHYAbstraction(load_bler_tables_from=[pusch1], device=dev)
print(f"(b) interp shape with PUSCH_table1 only = {tuple(small.bler_table_interp.shape)}; default shape = {shape0}")
small.bler_table_filenames = files
print(f"    after reassigning to all default files: categories in bler_table = {sorted(small.bler_table['category'].keys())}; interp shape = {tuple(small.bler_table_interp.shape)}")
try:
    o = small(torch.tensor([10]), sinr_eff=torch.tensor([10.0]), num_allocated_re=torch.tensor([1000]), mcs_table_index=2, mcs_category=1)
    print("    phy(cat1, table2) ->", o[3].tolist())
except Exception as e:
    print(f"    phy(cat1, table2) -> {type(e).__name__}: {e}")
print(f"    [control] fresh default PHYAbstraction(cat1, table2) tbler = {PHYAbstraction(device=dev)(torch.tensor([10]), sinr_eff=torch.tensor([10.0]), num_allocated_re=torch.tensor([1000]), mcs_table_index=2, mcs_category=1)[3].tolist()}")
big = PHYAbstraction(device=dev)
big.bler_table_filenames = [pusch1]
print(f"    large->small: categories in bler_table = {sorted(big.bler_table['category'].keys())}; interp shape = {tuple(big.bler_table_interp.shape)}; get_bler(cat1,t1,MCS10, 10 dB) = {float(big.get_bler(10, 1, 1, 1000, torch.tensor(10.0))):.4f}")
try:
    v = float(PHYAbstraction(load_bler_tables_from=[pusch1], device=dev).get_bler(10, 1, 1, 1000, torch.tensor(10.0)))
    print(f"    [control] fresh PUSCH_table1-only get_bler(cat1) = {v}")
except Exception as e:
    print(f"    [control] fresh PUSCH_table1-only get_bler(cat1) -> {type(e).__name__}: {e}")

# (c) new_bler_table merge
p4 = PHYAbstraction(device=dev)
before = p4.bler_table_interp.clone()
qq = lambda p, s: float(p.get_bler(15, 1, 0, 24, torch.tensor(10 ** (s / 10))))
pts = [0.0, 2.0, 4.0, 6.0, 8.0]
print(f"(c) before new_bler_table: get_bler(cat0/t1/MCS15/CBS24) at {pts} dB = {[round(qq(p4,s),4) for s in pts]}")
nf = os.path.join(OUT, "new_mcs15.json")
p4.new_bler_table([-5.0, 0.0, 2.0, 4.0, 6.0, 8.0, 10.0], [24, 500], {'category': {0: {'index': {1: {'MCS': [15]}}}}}, filename=nf, batch_size=50, max_mc_iter=20, verbose=False)
print(f"    after: bler_table MCS15 CBS keys = {sorted(p4.bler_table['category'][0]['index'][1]['MCS'][15]['CBS'].keys())}; interp identical to before: {torch.equal(before, p4.bler_table_interp)}")
print(f"    get_bler after (same object)               = {[round(qq(p4,s),4) for s in pts]}")
f2 = PHYAbstraction(load_bler_tables_from=files + [nf], device=dev)
print(f"    [control] fresh PHYAbstraction(default + new file) = {[round(qq(f2,s),4) for s in pts]}")
