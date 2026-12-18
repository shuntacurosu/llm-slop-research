# Finding 6: interleaved timing HEAD vs base in one process (same sionna.phy), exact reported setting
import sys, time, statistics, torch
sys.path.insert(0, "D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/slop-exp")
from common import *
import sionna.sys.topology as head
base = load_module_from(EXP + "/base/src/sionna/sys/topology.py", "topology_base")
print("head:", head.__file__, "\nbase:", base.__file__)
nthreads = int(sys.argv[1]) if len(sys.argv) > 1 else None
if nthreads: torch.set_num_threads(nthreads)
print("torch threads:", torch.get_num_threads())

def mk(mod, dev, prec):
    return mod.HexGrid(isd=200, num_rings=2, precision=prec, device=dev)

for dev, reps in [("cuda:0", 60), ("cpu", 20)]:
    for prec in ["single", "double"]:
        for mind in [0.0, 10.0]:
            gh, gb = mk(head, dev, prec), mk(base, dev, prec)
            for g in (gh, gb):
                for _ in range(3): g(64, 10, mind)
            th, tb = [], []
            for _ in range(reps):
                for g, ts in ((gh, th), (gb, tb)):
                    if dev != "cpu": torch.cuda.synchronize()
                    t0 = time.perf_counter(); g(64, 10, mind)
                    if dev != "cpu": torch.cuda.synchronize()
                    ts.append((time.perf_counter() - t0) * 1e3)
            mh, mb = statistics.median(th), statistics.median(tb)
            print(f"{dev:6s} {prec:6s} min={mind:4.0f}: HEAD {mh:7.2f} ms (sd {statistics.stdev(th):.2f})  "
                  f"BASE {mb:7.2f} ms (sd {statistics.stdev(tb):.2f})  ratio {mh/mb:.2f}  n={reps}")
