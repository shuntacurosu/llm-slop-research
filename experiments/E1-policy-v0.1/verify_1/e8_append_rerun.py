
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import os, json, shutil, inspect, textwrap, hashlib, warnings
from sionna.sys import PHYAbstraction
warnings.simplefilter("ignore", RuntimeWarning)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out8b")
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
ORIG = PHYAbstraction.new_bler_table
COMMON = dict(max_mc_iter=15, batch_size=10, verbose=False)
SNR = [-5.0, 0.0, 5.0, 10.0, 15.0]; CBS = [24, 500]

def make_patched():
    src = textwrap.dedent(inspect.getsource(ORIG)); n = 0
    for a, b in [('][mcs] = {"CBS": {}, "SNR_db": snr_dbs}', '][int(mcs)] = {"CBS": {}, "SNR_db": [float(x) for x in snr_dbs]}'),
                 ('][mcs]["CBS"][cbs] = {', '][int(mcs)]["CBS"][int(cbs)] = {')]:
        assert src.count(a) == 1; src = src.replace(a, b); n += 1
    a = 'with open(filename, "w", encoding="utf-8") as file:\n'
    i = src.index(a); j = src.index("json.dump(new_table, file, indent=6)", i)
    indent = src[src.rfind("\n", 0, j) + 1:j]
    old = src[i:j] + "json.dump(new_table, file, indent=6)"
    new = ('with open(filename + ".tmp", "w", encoding="utf-8") as file:\n' + indent + "json.dump(new_table, file, indent=6)\n"
           + indent + "file.close(); os.replace(filename + '.tmp', filename)")
    assert src.count(old) == 1; src = src.replace(old, new); n += 1
    ns = dict(vars(_pa)); exec(compile(src, "<patched new_bler_table>", "exec"), ns)
    print(f"   [patch] proposed fix: {n} replacements applied")
    return ns["new_bler_table"]

def load_check(path):
    try:
        p = PHYAbstraction(load_bler_tables_from=path)
        cats = {c: {t: sorted(p.bler_table['category'][c]['index'][t]['MCS'].keys()) for t in p.bler_table['category'][c]['index']} for c in p.bler_table['category']}
        finite = {c: int(torch.isfinite(p.bler_table_interp[c]).any(dim=(-1, -2)).sum()) for c in range(p.bler_table_interp.shape[0])}
        return f"OK; MCS per (cat,table) = {cats}; #(table,MCS) rows with finite interp BLER per cat = {finite}"
    except Exception as e:
        return f"FAILS: {type(e).__name__}: {str(e).splitlines()[0]}"

for label, patched in [("E0 original code", False), ("E3 proposed fix", True), ("Ectl original code, cb_sizes python ints", False)]:
    print(f"\n=== {label}")
    PHYAbstraction.new_bler_table = ORIG
    f = os.path.join(OUT, label.split()[0] + ".json")
    PHYAbstraction().new_bler_table(SNR, CBS, {'category': {0: {'index': {1: {'MCS': [15]}}}, 1: {'index': {1: {'MCS': [10]}}}}}, filename=f, **COMMON)
    before = open(f, "rb").read()
    print(f"   seeded: {len(before)} bytes, contains cat1/MCS10 key '\"10\"': {b'\"10\"' in before}")
    print("   load seeded:", load_check(f))
    if patched:
        PHYAbstraction.new_bler_table = make_patched()
    cbs_new = [24, 500] if label.startswith("Ectl") else np.array([24, 500])
    try:
        PHYAbstraction().new_bler_table(SNR, cbs_new, {'category': {0: {'index': {1: {'MCS': [14]}}}}}, filename=f, write_mode='a', **COMMON)
        print("   append call: returned OK")
    except Exception as e:
        print(f"   append call: {type(e).__name__}: {e}")
    after = open(f, "rb").read()
    print(f"   after: {len(after)} bytes, contains '\"10\"' (cat1 data): {b'\"10\"' in after}, leftover .tmp: {os.path.exists(f + '.tmp')}")
    PHYAbstraction.new_bler_table = ORIG
    print("   load after:", load_check(f))
