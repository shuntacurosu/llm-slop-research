"""exp1: rate_achieved_past of a UT whose achieved rate is always 0.
Reproduce the update in scheduling.py:221 (beta*T + (1-beta)*0) in float32
and float64 on CPU eager, CUDA eager, CUDA torch.compile; also with CPU FTZ."""
import math, sys, torch
torch.manual_seed(0)
beta = 0.98
N = 20000

def run(device, dtype, compiled=False):
    T = torch.ones(1, dtype=dtype, device=device)
    r = torch.zeros(1, dtype=dtype, device=device)
    def upd(T, r):
        return beta * T + (1 - beta) * r
    f = torch.compile(upd) if compiled else upd
    tiny = torch.finfo(dtype).tiny
    first_sub = None; first_zero = None
    for t in range(1, N + 1):
        T = f(T, r)
        v = T.item()
        if first_sub is None and 0 < v < tiny: first_sub = t
        if v == 0.0:
            first_zero = t; break
    return first_sub, first_zero, T.item()

print("torch", torch.__version__, "cuda", torch.cuda.is_available())
for dtype in [torch.float32, torch.float64]:
    tiny = torch.finfo(dtype).tiny
    sub_min = tiny * torch.finfo(dtype).eps  # smallest subnormal
    print(f"[{dtype}] analytic slots: below normal min = {math.log(tiny)/math.log(beta):.1f}, "
          f"below smallest subnormal = {math.log(sub_min)/math.log(beta):.1f}")
    print("  cpu eager      :", run("cpu", dtype))
    if torch.cuda.is_available():
        print("  cuda eager     :", run("cuda", dtype))
        print("  cuda compiled  :", run("cuda", dtype, compiled=True))
torch.set_flush_denormal(True)
print("  cpu eager FTZ (float32):", run("cpu", torch.float32))
torch.set_flush_denormal(False)
# fixed point in units of smallest float32 subnormal
s = torch.finfo(torch.float32).tiny * torch.finfo(torch.float32).eps
T = torch.ones(1, dtype=torch.float32)
for _ in range(N): T = beta * T
print("float32 cpu stuck value / smallest subnormal =", T.item() / s)
