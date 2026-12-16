
import os, json, sys, numpy as np, torch
from sionna.sys import PHYAbstraction
d = sys.argv[1]
phy = PHYAbstraction()
kw = dict(max_mc_iter=1, batch_size=10, verbose=False)
sim_set = {'category': {0: {'index': {1: {'MCS': [15]}}}}}
snr = np.linspace(-5, 25, 2)

def show(fn):
    if not os.path.exists(fn): return "file not exists"
    t = open(fn, encoding="utf-8").read()
    try:
        json.loads(t); ok = "valid JSON"
    except Exception as e:
        ok = f"INVALID JSON ({type(e).__name__})"
    return f"{len(t)} bytes, {ok}, tail={t[-60:]!r}"

# (0) docstring example as written (np inputs, no filename)
try:
    phy.new_bler_table(snr, np.arange(24, 1100, 1000), sim_set, **kw)
    print("(0) docstring例（filename なし, np.arange）: OK")
except Exception as e:
    print("(0) raised", type(e).__name__, e)

# (1) np.arange cb_sizes + filename (new file)
f1 = os.path.join(d, "t1.json")
try:
    phy.new_bler_table(snr, np.arange(24, 1100, 1000), sim_set, filename=f1, **kw)
    print("(1) np cb_sizes + filename: OK")
except Exception as e:
    print("(1) np cb_sizes + filename raised", type(e).__name__, str(e)[:100])
print("    file:", show(f1))

# (2) control: python int list
f2 = os.path.join(d, "t2.json")
phy.new_bler_table(snr, [24, 1024], sim_set, filename=f2, **kw)
print("(2) python list + filename: OK; file:", show(f2))

# (3) np MCS (python cb_sizes)
f3 = os.path.join(d, "t3.json")
try:
    phy.new_bler_table(snr, [24], {'category': {0: {'index': {1: {'MCS': list(np.arange(15, 16))}}}}}, filename=f3, **kw)
    print("(3) np MCS + filename: OK")
except Exception as e:
    print("(3) np MCS + filename raised", type(e).__name__, str(e)[:100])
print("    file:", show(f3))

# (4) write_mode='a' onto existing valid file (copy of t2), np cb_sizes
f4 = os.path.join(d, "t4.json")
open(f4, "w", encoding="utf-8").write(open(f2, encoding="utf-8").read())
print("(4) before:", show(f4))
try:
    phy.new_bler_table(snr, np.arange(2024, 2100, 1000), {'category': {0: {'index': {1: {'MCS': [16]}}}}}, filename=f4, write_mode="a", **kw)
    print("(4) append np cb_sizes: OK")
except Exception as e:
    print("(4) append np cb_sizes raised", type(e).__name__, str(e)[:100])
print("    after:", show(f4))
