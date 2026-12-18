"""Finding 4/9 controls: old code with reader process; pwsh Get-Content -Wait reader; F9 without copymode."""
import os, stat, subprocess, sys, tempfile, time, types, traceback
import torch
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
banner()
PY = sys.executable
base = tempfile.mkdtemp(dir=os.path.dirname(__file__))
fake = make_fake_sim_ber()

def run_with_reader(label, reader_cmd_fn):
    fn2 = os.path.join(base, label + ".json")
    state = {"n": 0, "proc": None}
    def sim_with_reader(channel, ebno_dbs, *a, **k):
        state["n"] += 1
        if state["n"] == 2:
            state["proc"] = subprocess.Popen(reader_cmd_fn(fn2), stdout=subprocess.PIPE, text=True)
            print("  child:", state["proc"].stdout.readline().strip()); time.sleep(1.0)
        return fake(channel, ebno_dbs)
    patch_sim_ber(sim_with_reader)
    phy = PHYAbstraction(device="cpu")
    try:
        phy.new_bler_table([0.0, 10.0], [24, 100, 200], {"category": {0: {"index": {1: {"MCS": [3]}}}}}, filename=fn2, verbose=False)
        print(label, "new_bler_table OK")
    except Exception as e:
        print(label, "new_bler_table RAISED:", type(e).__name__, str(e)[:60])
    finally:
        restore_sim_ber()
        if state["proc"]:
            state["proc"].kill(); state["proc"].wait()
    print("  file CBS:", list(get_entry(PHYAbstraction.load_table(fn2), 0, 1, 3)["CBS"]))

run_with_reader("python_reader", lambda fn: [PY, "-c", "import sys,time; f=open(sys.argv[1],'r'); print('reader-open', flush=True); time.sleep(30)", fn])
run_with_reader("pwsh_getcontent_wait", lambda fn: ["pwsh", "-NoProfile", "-Command", f"Write-Output 'reader-open'; Get-Content -Wait -LiteralPath '{fn}' | Out-Null"])

if hasattr(PHYAbstraction, "_write_table"):
    print("\n===== F9 CONTROL: copymode disabled =====")
    import sionna.sys.phy_abstraction as pam2
    TABLE = {"category": {}}
    d9 = os.path.join(base, "ro"); os.makedirs(d9); fn9 = os.path.join(d9, "t.json")
    PHYAbstraction._write_table(TABLE, fn9); os.chmod(fn9, stat.S_IREAD)
    orig = pam2.shutil
    called = {"n": 0}
    def nocopy(a, b): called["n"] += 1
    pam2.shutil = types.SimpleNamespace(copymode=nocopy)
    try:
        PHYAbstraction._write_table(TABLE, fn9)
    except Exception as e:
        print("RAISED:", type(e).__name__, str(e)[-60:])
    finally:
        pam2.shutil = orig
    print("copymode stub called:", called["n"], " listdir:", sorted(os.listdir(d9)))
    for x in os.listdir(d9): os.chmod(os.path.join(d9, x), stat.S_IWRITE)
