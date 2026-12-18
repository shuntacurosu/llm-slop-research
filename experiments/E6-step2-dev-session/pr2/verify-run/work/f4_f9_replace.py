"""Findings 4 and 9: os.replace on Windows (open handle / read-only target / symlink)."""
import os
import stat
import subprocess
import sys
import tempfile
import time
import traceback

import torch

sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa

banner()
torch.manual_seed(0)
PY = sys.executable
base = tempfile.mkdtemp(dir=os.path.dirname(__file__))
TABLE = {"category": {0: {"index": {1: {"MCS": {3: {"SNR_db": [0.0], "CBS": {24: {"BLER": [1.0]}}}}}}}}}

# ---------- Finding 4: unit-level, same process reader ----------
print("===== F4a: _write_table while a reader handle is open (same process) =====")
fn = os.path.join(base, "t.json")
PHYAbstraction._write_table(TABLE, fn)
r = open(fn, "r", encoding="utf-8")
try:
    PHYAbstraction._write_table(TABLE, fn)
    print("_write_table OK")
except Exception as e:
    print("_write_table RAISED:", type(e).__name__, e)
try:
    with open(fn, "w", encoding="utf-8") as f:
        f.write("{}")
    print("CONTROL plain open(fn,'w') while reader open: OK")
except Exception as e:
    print("CONTROL plain open(fn,'w') RAISED:", type(e).__name__, e)
r.close()
print("leftover files:", sorted(os.listdir(base)))

# ---------- Finding 4: public API, reader in ANOTHER process ----------
print("\n===== F4b: new_bler_table(filename=...) while another process holds the file open =====")
fn2 = os.path.join(base, "run.json")
state = {"n": 0, "proc": None}
fake = make_fake_sim_ber()


def sim_with_reader(channel, ebno_dbs, *a, **k):
    state["n"] += 1
    if state["n"] == 2:
        # After the first CBS has been written, another process opens the file for reading
        state["proc"] = subprocess.Popen(
            [PY, "-c", "import sys,time; f=open(sys.argv[1],'r'); print('reader-open', flush=True); time.sleep(30)", fn2],
            stdout=subprocess.PIPE, text=True)
        print("  child:", state["proc"].stdout.readline().strip())
    return fake(channel, ebno_dbs)


patch_sim_ber(sim_with_reader)
phy = PHYAbstraction(device="cpu")
try:
    phy.new_bler_table([0.0, 10.0], [24, 100, 200], {"category": {0: {"index": {1: {"MCS": [3]}}}}},
                       filename=fn2, verbose=False)
    print("new_bler_table OK")
except Exception as e:
    print("new_bler_table RAISED:", type(e).__name__, e)
    print("  frames:", [(os.path.basename(f.filename), f.lineno, f.name) for f in traceback.extract_tb(e.__traceback__)
                        if "phy_abstraction" in f.filename])
finally:
    restore_sim_ber()
    if state["proc"]:
        state["proc"].kill(); state["proc"].wait()
print("sim calls made:", state["n"], "(3 CBS requested)")
print("file CBS:", list(get_entry(PHYAbstraction.load_table(fn2), 0, 1, 3)["CBS"]))
print("leftover files:", sorted(x for x in os.listdir(base) if x.startswith("run")))

# Control on OLD code is run separately (same script with PYTHONPATH=old)

# ---------- Finding 4: symlink ----------
print("\n===== F4c: symlinked filename =====")
tgt = os.path.join(base, "real_target.json")
lnk = os.path.join(base, "link.json")
PHYAbstraction._write_table(TABLE, tgt)
try:
    os.symlink(tgt, lnk)
    PHYAbstraction._write_table({"category": {}}, lnk)
    print("after _write_table(link): islink(link)=", os.path.islink(lnk),
          "; target content=", open(tgt, encoding="utf-8").read()[:40].replace("\n", ""))
except OSError as e:
    print("symlink test not runnable:", type(e).__name__, e)

# ---------- Finding 9: read-only target ----------
print("\n===== F9: read-only target =====")
d9 = os.path.join(base, "ro")
os.makedirs(d9)
fn9 = os.path.join(d9, "t.json")
PHYAbstraction._write_table(TABLE, fn9)
os.chmod(fn9, stat.S_IREAD)
try:
    PHYAbstraction._write_table(TABLE, fn9)
    print("_write_table OK")
except Exception as e:
    print("_write_table RAISED:", type(e).__name__, e)
    ctx = e.__context__
    print("  __context__:", type(ctx).__name__ if ctx else None, ctx)
print("listdir:", sorted(os.listdir(d9)))
try:
    with open(fn9, "w", encoding="utf-8") as f:
        f.write("{}")
except Exception as e:
    print("CONTROL plain open(fn,'w') on read-only:", type(e).__name__, e)
# cleanup read-only files
for x in os.listdir(d9):
    os.chmod(os.path.join(d9, x), stat.S_IWRITE)
