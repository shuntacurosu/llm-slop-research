
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import os, json, shutil, inspect, textwrap, warnings
from sionna.sys import PHYAbstraction
warnings.simplefilter("ignore", RuntimeWarning)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out9"); shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
ORIG = PHYAbstraction.new_bler_table
COMMON = dict(max_mc_iter=15, batch_size=10, verbose=False)
SNR = [-5.0, 0.0, 5.0, 10.0, 15.0]
def patched():
    src = textwrap.dedent(inspect.getsource(ORIG))
    a = "if n_sims_mcs == 1:"
    assert src.count(a) == 1
    b = ('if n_sims_mcs == 1 and not (mcs in new_table["category"][category]["index"][table_index]["MCS"] '
         'and list(new_table["category"][category]["index"][table_index]["MCS"][mcs]["SNR_db"]) == list(snr_dbs)):')
    src = src.replace(a, b)
    ns = dict(vars(_pa)); exec(compile(src, "<patched new_bler_table>", "exec"), ns)
    print("   [patch] keep existing MCS entry when SNR grid matches: 1 replacement applied")
    return ns["new_bler_table"]
for label, use_patch in [("original", False), ("patched(control)", True)]:
    f = os.path.join(OUT, label.split("(")[0] + ".json")
    PHYAbstraction.new_bler_table = ORIG
    PHYAbstraction().new_bler_table(SNR, [24, 500], {'category': {0: {'index': {1: {'MCS': [15]}}}}}, filename=f, **COMMON)
    d0 = json.load(open(f))
    print(f"\n=== {label}: seeded file MCS15 CBS = {list(d0['category']['0']['index']['1']['MCS']['15']['CBS'].keys())}")
    if use_patch:
        PHYAbstraction.new_bler_table = patched()
    ret = PHYAbstraction().new_bler_table(SNR, [1000, 2000], {'category': {0: {'index': {1: {'MCS': [15]}}}}}, filename=f, write_mode='a', **COMMON)
    PHYAbstraction.new_bler_table = ORIG
    d1 = json.load(open(f))
    print(f"   after write_mode='a' with CBS [1000, 2000]: file MCS15 CBS = {list(d1['category']['0']['index']['1']['MCS']['15']['CBS'].keys())}; returned CBS = {sorted(ret['category'][0]['index'][1]['MCS'][15]['CBS'].keys())}")
    p = PHYAbstraction(load_bler_tables_from=f)
    print(f"   PHYAbstraction(load_bler_tables_from=file): MCS15 CBS = {sorted(p.bler_table['category'][0]['index'][1]['MCS'][15]['CBS'].keys())}")
