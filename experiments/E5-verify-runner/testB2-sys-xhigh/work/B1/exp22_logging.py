"""id 22: new_bler_table(filename_log=...) の logging.basicConfig の副作用・無効化"""
import os, sys, logging, warnings, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
print("phy_abstraction from", pa.__file__)
warnings.simplefilter("ignore"); torch.manual_seed(0)
from sionna.phy import config
config.seed = 0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exp22"); os.makedirs(OUT, exist_ok=True)
scenario = sys.argv[1]
def p(name): return os.path.join(OUT, f"{scenario}_{name}")
for n in ("a.log", "b.log"):
    if os.path.exists(p(n)): os.remove(p(n))
SIM = {"category": {0: {"index": {1: {"MCS": [10]}}}}}
def gen(log, mcs=10):
    phy = PHYAbstraction(load_bler_tables_from="")
    phy.new_bler_table([0, 20], [50, 100], {"category": {0: {"index": {1: {"MCS": [mcs]}}}}},
                       max_mc_iter=1, batch_size=4, verbose=False, filename_log=log)
def show(n):
    f = p(n)
    if not os.path.exists(f): print(f"   {n}: NOT CREATED"); return
    txt = open(f).read()
    print(f"   {n}: exists, lines={len(txt.splitlines())}, has MCS=10 run: {'MCS=10' in txt}, has MCS=11 run: {'MCS=11' in txt}, has foreign msg: {'FOREIGN' in txt}")

if scenario == "two_calls":
    gen(p("a.log"), 10)
    gen(p("b.log"), 11)
    logging.getLogger("some.other.module").info("FOREIGN message from another module")
    print("root handlers:", logging.getLogger().handlers, "root level:", logging.getLevelName(logging.getLogger().level))
    show("a.log"); show("b.log")
elif scenario == "preconfigured":
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)   # アプリ側が先に設定済み
    gen(p("a.log"), 10)
    show("a.log")
elif scenario == "control_force":
    # 対照: basicConfig に force=True を付けた版（毎回ハンドラを差し替える）で症状が消えるか
    orig = logging.basicConfig
    n = {"c": 0}
    def bc(**kw):
        n["c"] += 1; kw["force"] = True; return orig(**kw)
    pa.logging.basicConfig = bc
    gen(p("a.log"), 10); gen(p("b.log"), 11)
    pa.logging.basicConfig = orig
    print("patched basicConfig called", n["c"], "times")
    show("a.log"); show("b.log")
