"""Issue 3: moving_average with a torch tensor returns a list of 0-d tensors."""
import statistics
import time

import torch

from _helper import show_origin
from sionna.sys.utils import moving_average

show_origin()
torch.manual_seed(0)


def ma_torch(x, window):
    """Control: tensor-native version (cumsum difference), docstring length."""
    c = torch.cumsum(torch.cat([x.new_zeros(1), x]), 0)
    return (c[window:] - c[:-window]) / window


x = torch.arange(10.0)
out = moving_average(x, 3)
print("type(out) =", type(out).__name__, " len =", len(out))
print("element types/shapes:", {(type(e).__name__, tuple(e.shape)) for e in out})
print("values:", [round(e.item(), 4) for e in out])

for label, f in [
    ("out.shape", lambda: out.shape),
    ("torch.mean(out)", lambda: torch.mean(out)),
    ("out * 2", lambda: out * 2),
    ("torch.stack(out).shape", lambda: torch.stack(out).shape),
]:
    try:
        print(f"  {label:<24} -> {f()!r}")
    except Exception as e:  # noqa: BLE001
        print(f"  {label:<24} -> raises {type(e).__name__}: {e}")

ctrl = ma_torch(x, 3)
print("control ma_torch: type", type(ctrl).__name__, "shape", tuple(ctrl.shape), "values", ctrl.tolist())

# Differentiability: does the gradient flow through the list elements?
xg = torch.arange(10.0, requires_grad=True)
outg = moving_average(xg, 3)
print("\nrequires_grad of elements:", {e.requires_grad for e in outg}, " grad_fn:", outg[0].grad_fn)
torch.stack(outg).sum().backward()
print("x.grad via current impl :", xg.grad.tolist())
xg2 = torch.arange(10.0, requires_grad=True)
ma_torch(xg2, 3)[:-1].sum().backward()  # same 7 windows as current impl
print("x.grad via ma_torch[:-1]:", xg2.grad.tolist())
print("grads equal:", torch.equal(xg.grad, xg2.grad))

# Batched (2-D) input: len(x) is the batch dimension
xb = torch.arange(20.0).reshape(2, 10)
try:
    print("\n2-D input [2,10], window=3 ->", moving_average(xb, 3))
except Exception as e:  # noqa: BLE001
    print("\n2-D input raises", type(e).__name__, e)
xb2 = torch.arange(20.0).reshape(4, 5)
r = moving_average(xb2, 2)
print("2-D input [4,5], window=2 -> list of", len(r), "tensors of shape", tuple(r[0].shape),
      "(averages along dim 0, not along time)")

# Speed
def bench(fn, *a, reps=5):
    ts = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn(*a)
        ts.append(time.perf_counter() - t0)
    return statistics.median(ts), statistics.stdev(ts) if len(ts) > 1 else 0.0

print("\nTiming (median of 5, seconds; CPU):")
for n, w in [(1_000, 10), (10_000, 100)]:
    xt = torch.randn(n)
    xl = xt.tolist()
    t_cur_t = bench(moving_average, xt, w, reps=3)
    t_cur_l = bench(moving_average, xl, w)
    t_ctrl = bench(ma_torch, xt, w)
    print(f"  n={n:>6} w={w:>4}: current(tensor) {t_cur_t[0]:.4f}s (sd {t_cur_t[1]:.4f}) | "
          f"current(list) {t_cur_l[0]:.4f}s | ma_torch {t_ctrl[0]:.6f}s | "
          f"tensor/list ratio {t_cur_t[0] / t_cur_l[0]:.1f}x | tensor/ma_torch {t_cur_t[0] / t_ctrl[0]:.0f}x")
