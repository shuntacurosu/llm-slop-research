
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import os, json, shutil, inspect, textwrap, traceback, hashlib
from sionna.sys import PHYAbstraction

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out8")
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
ORIG = PHYAbstraction.new_bler_table

def make_patched(fix_types, fix_atomic):
    src = textwrap.dedent(inspect.getsource(ORIG))
    n = 0
    if fix_types:
        a = '][mcs] = {"CBS": {}, "SNR_db": snr_dbs}'
        b = '][int(mcs)] = {"CBS": {}, "SNR_db": [float(x) for x in snr_dbs]}'
        assert src.count(a) == 1; src = src.replace(a, b); n += 1
        a = '][mcs]["CBS"][cbs] = {'
        b = '][int(mcs)]["CBS"][int(cbs)] = {'
        assert src.count(a) == 1; src = src.replace(a, b); n += 1
    if fix_atomic:
        a = 'with open(filename, "w", encoding="utf-8") as file:\n'
        i = src.index(a); j = src.index("json.dump(new_table, file, indent=6)", i)
        line_start = src.rfind("\n", 0, j) + 1; indent = src[line_start:j]
        old = src[i:j] + "json.dump(new_table, file, indent=6)"
        new = ('with open(filename + ".tmp", "w", encoding="utf-8") as file:\n'
               + indent + "json.dump(new_table, file, indent=6)\n"
               + indent + "file.close(); os.replace(filename + '.tmp', filename)")
        assert src.count(old) == 1; src = src.replace(old, new); n += 1
    ns = dict(vars(_pa))
    exec(compile(src, "<patched new_bler_table>", "exec"), ns)
    print(f"   [patch] fix_types={fix_types} fix_atomic={fix_atomic}: {n} replacements applied")
    return ns["new_bler_table"]

def file_state(path):
    if not os.path.exists(path):
        return "file does not exist"
    raw = open(path, "rb").read()
    try:
        json.loads(raw.decode("utf-8")); ok = "json.load OK"
    except Exception as e:
        ok = f"json.load FAILS: {type(e).__name__}: {e}"
    return f"size={len(raw)} bytes sha1={hashlib.sha1(raw).hexdigest()[:10]} | {ok}"

def call(phy, label, *a, **k):
    print(f"\n--- {label}")
    try:
        t = phy.new_bler_table(*a, **k)
        print("   returned OK")
        return t
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)
        where = [f"{os.path.basename(f.filename)}:{f.lineno}" for f in tb if "phy_abstraction" in f.filename or "patched" in f.filename]
        print(f"   EXCEPTION {type(e).__name__}: {e}  (raised through {where})")
        return None

COMMON = dict(max_mc_iter=15, batch_size=10, verbose=False)
# Docstring example values (phy_abstraction.py:191-198)
snr_doc = np.linspace(-5, 25, 5)
cbs_doc = np.arange(24, 8448, 1000)
sim_doc = {'category': {0: {'index': {1: {'MCS': [15]}}}}}
print("types: snr_doc elem", type(list(snr_doc)[0]).__name__, "| cbs_doc elem", type(list(cbs_doc)[0]).__name__)

phy = PHYAbstraction()
print("device:", phy.device)

# A: docstring example + filename
fA = os.path.join(OUT, "A_docstring.json")
call(phy, "A: docstring example (np.arange cb_sizes) + filename", snr_doc, cbs_doc, sim_doc, filename=fA, **COMMON)
print("   file:", file_state(fA))
if os.path.exists(fA):
    print("   file content (repr):", repr(open(fA, encoding="utf-8").read()[-200:]))
print("   in-memory: bler_table cat0/idx1/MCS15 CBS keys:", sorted(phy.bler_table['category'][0]['index'][1]['MCS'][15]['CBS'].keys())[:12])

# B: MCS given as numpy ints, CBS as python ints
fB = os.path.join(OUT, "B_mcs_numpy.json")
call(phy, "B: MCS as np.array([15]), cb_sizes python ints", [0.0, 5.0], [24], {'category': {0: {'index': {1: {'MCS': np.array([15])}}}}}, filename=fB, **COMMON)
print("   file:", file_state(fB))

# F: snr_dbs as float32 values, CBS python ints
fF = os.path.join(OUT, "F_snr_float32.json")
call(phy, "F: snr_dbs np.float32, cb_sizes python ints", np.array([0.0, 5.0], dtype=np.float32), [24], sim_doc, filename=fF, **COMMON)
print("   file:", file_state(fF))

# C: control - same as A but python ints
fC = os.path.join(OUT, "C_control_pyints.json")
tC = call(phy, "C: control, cb_sizes as python ints", snr_doc, [int(x) for x in cbs_doc], sim_doc, filename=fC, **COMMON)
print("   file:", file_state(fC))
if tC is not None:
    print("   saved CBS keys:", list(json.load(open(fC))['category']['0']['index']['1']['MCS']['15']['CBS'].keys()))

# E: append-mode data loss
def seed_file(path):
    p = PHYAbstraction()
    p.new_bler_table([0.0, 5.0], [24], {'category': {0: {'index': {1: {'MCS': [15]}}}, 1: {'index': {1: {'MCS': [10]}}}}}, filename=path, **COMMON)
    return open(path, "rb").read()

for label, fix_types, fix_atomic in [("E0: original code", False, False),
                                     ("E1: patched, atomic write only", False, True),
                                     ("E2: patched, int/float conversion only", True, False),
                                     ("E3: patched, both (proposed fix)", True, True)]:
    fE = os.path.join(OUT, label.split(":")[0] + "_append.json")
    PHYAbstraction.new_bler_table = ORIG
    before = seed_file(fE)
    d = json.loads(before)
    print(f"\n=== {label}")
    print("   seeded file:", file_state(fE), "| categories in file:", list(d['category'].keys()),
          "| cat1 MCS keys:", list(d['category']['1']['index']['1']['MCS'].keys()))
    if fix_types or fix_atomic:
        PHYAbstraction.new_bler_table = make_patched(fix_types, fix_atomic)
    p = PHYAbstraction()
    call(p, f"{label}: write_mode='a', cat0/idx1/MCS14, cb_sizes=np.array([24])", [0.0, 5.0], np.array([24]),
         {'category': {0: {'index': {1: {'MCS': [14]}}}}}, filename=fE, write_mode='a', **COMMON)
    print("   file after:", file_state(fE), "| identical to seeded:", open(fE, "rb").read() == before)
    txt = open(fE, encoding="utf-8").read()
    print("   tail:", repr(txt[-120:]))
    try:
        d2 = json.loads(txt)
        print("   categories now:", list(d2['category'].keys()), "| cat0 MCS:", list(d2['category']['0']['index']['1']['MCS'].keys()),
              "| CBS key types ok")
    except Exception as e:
        print("   cat-1 block ('\"1\": {' at top level of category) present in text:", '"1": {\n                  "index"' in txt)
    print("   leftover .tmp:", os.path.exists(fE + ".tmp"))
    try:
        PHYAbstraction.new_bler_table = ORIG
        PHYAbstraction(load_bler_tables_from=fE)
        print("   PHYAbstraction(load_bler_tables_from=file): OK")
    except Exception as e:
        print(f"   PHYAbstraction(load_bler_tables_from=file): {type(e).__name__}: {e}")
PHYAbstraction.new_bler_table = ORIG
