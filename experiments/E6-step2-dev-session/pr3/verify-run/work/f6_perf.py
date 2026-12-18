# Finding 6: runtime of HexGrid.call, HEAD vs base, CUDA and CPU
import sys, time, statistics, torch
import sionna.sys.topology as topo_mod
print("topology module:", topo_mod.__file__, "| _NUM_BISECTION_ITER" , getattr(topo_mod, "_NUM_BISECTION_ITER", "n/a"))
iters_override = None
if len(sys.argv) > 1 and sys.argv[1] != "none":
    iters_override = int(sys.argv[1])
    topo_mod._NUM_BISECTION_ITER = iters_override
    print("override _NUM_BISECTION_ITER ->", topo_mod._NUM_BISECTION_ITER)
from sionna.phy import config
torch.manual_seed(0); config.seed = 0

def bench(device, reps, min_d=0.0):
    g = topo_mod.HexGrid(isd=200, num_rings=2, cell_height=10.0, precision="single", device=device)
    for _ in range(5):
        g(64, 10, min_d, min_ut_height=1.5, max_ut_height=1.5)
    ts = []
    for _ in range(reps):
        if device.startswith("cuda"): torch.cuda.synchronize()
        t0 = time.perf_counter()
        g(64, 10, min_d, min_ut_height=1.5, max_ut_height=1.5)
        if device.startswith("cuda"): torch.cuda.synchronize()
        ts.append((time.perf_counter() - t0) * 1e3)
    return statistics.median(ts), statistics.stdev(ts), len(ts)

for dev, reps in [("cuda:0", 100), ("cpu", 30)]:
    m, s, n = bench(dev, reps)
    print(f"{dev}: median {m:.2f} ms  (stdev {s:.2f} ms, n={n})")

# kernel launch count on CUDA
from torch.profiler import profile, ProfilerActivity
g = topo_mod.HexGrid(isd=200, num_rings=2, cell_height=10.0, precision="single", device="cuda:0")
g(64, 10, 0.0, min_ut_height=1.5, max_ut_height=1.5)
torch.cuda.synchronize()
with profile(activities=[ProfilerActivity.CUDA]) as prof:
    g(64, 10, 0.0, min_ut_height=1.5, max_ut_height=1.5)
    torch.cuda.synchronize()
nk = sum(e.count for e in prof.key_averages() if e.device_type == torch.autograd.DeviceType.CUDA)
print("CUDA kernel events per call:", nk)
