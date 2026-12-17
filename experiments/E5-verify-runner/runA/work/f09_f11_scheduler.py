"""Verify #9 (tuple batch_size) and #11 (zero-rate UT -> 0/0 NaN -> argmax)."""
import sys
import torch
import sionna.sys.scheduling as SCH
from sionna.phy import config
from sionna.sys import PFSchedulerSUMIMO, OuterLoopLinkAdaptation, PHYAbstraction
import warnings

dev = sys.argv[1] if len(sys.argv) > 1 else "cpu"
config.device = dev
print("scheduling from:", SCH.__file__, "device:", dev)

# ----------------------------------------------------------------- #9
print("== #9")
for bs in ((2,), torch.Size([2]), (), [2], 2):
    try:
        s = PFSchedulerSUMIMO(3, 4, 2, batch_size=bs, device=dev)
        shape = (list(bs) if not isinstance(bs, int) else [bs])
        out = s(torch.ones(*shape, 3, device=dev), torch.rand(*shape, 2, 4, 3, device=dev))
        print(f"  PFSchedulerSUMIMO(batch_size={bs!r}) -> ok, out shape {tuple(out.shape)}")
    except Exception as ex:
        print(f"  PFSchedulerSUMIMO(batch_size={bs!r}) raised {type(ex).__name__}: {ex}")
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    pa = PHYAbstraction(device=dev)
for bs in ((2, 3), [2, 3], torch.Size([2, 3])):
    try:
        o = OuterLoopLinkAdaptation(pa, num_ut=4, batch_size=bs, device=dev)
        m = o(torch.full((2, 3, 4), 100, device=dev), torch.ones(2, 3, 4, dtype=torch.int32, device=dev),
              torch.full((2, 3, 4), 10.0, device=dev))
        print(f"  OLLA(batch_size={bs!r}) -> ok, out shape {tuple(m.shape)}")
    except Exception as ex:
        print(f"  OLLA(batch_size={bs!r}) raised {type(ex).__name__}: {str(ex)[:120]}")

# ----------------------------------------------------------------- #11
print("== #11")
for dtype_prec in ("single", "double"):
    torch.manual_seed(0)
    num_ut, nf, ns = 3, 4, 2
    s = PFSchedulerSUMIMO(num_ut, nf, ns, batch_size=None, beta=0.98, precision=dtype_prec, device=dev)
    first_zero = None
    first_sched = None
    last_val = None
    n_slots = 40000 if dtype_prec == "double" else 8000
    for t in range(n_slots):
        ach = torch.rand(ns, nf, num_ut, device=dev) * 10 + 1
        ach[..., 0] = 0.0  # UT 0 out of coverage
        # rate in last slot: what each UT got (UT0 always 0)
        if t == 0:
            last = torch.zeros(num_ut, device=dev)
        is_s = s(last, ach)
        last = (is_s[..., 0].float() * ach).sum(dim=(0, 1))
        r0 = s.rate_achieved_past[0].item()
        if r0 == 0.0 and first_zero is None:
            first_zero = t
        if is_s[..., 0, 0].any() and first_sched is None:
            first_sched = t
        last_val = r0
    print(f"  precision={dtype_prec}: UT0 avg-rate first exactly 0 at slot {first_zero}; final value {last_val!r}; "
          f"UT0 first scheduled at slot {first_sched}; UT0 share in final slot {is_s[..., 0, 0].float().mean().item():.2f}")

# float32 arithmetic of the recursion itself
x = torch.tensor(1.0, dtype=torch.float32, device=dev)
for t in range(1, 20001):
    x = 0.98 * x + (1 - 0.98) * torch.tensor(0.0, device=dev)
    if t in (1000, 4000, 5000, 5100, 5112, 5200, 6000, 20000):
        print(f"  float32 0.98^t recursion t={t}: {x.item()!r}")
print("  torch.get_flush_denormal hint: set_flush_denormal returns", torch.set_flush_denormal(False))

# Is NaN argmax preferred? direct check
m = torch.tensor([[float('nan'), 5.0, 1.0]], device=dev)
print("  argmax([nan,5,1]) =", torch.argmax(m, -1).item())

# Reachability with flush-denormal mode on CPU
if dev == "cpu":
    torch.set_flush_denormal(True)
    s = PFSchedulerSUMIMO(3, 4, 2, beta=0.98, device=dev)
    fz = None
    for t in range(8000):
        ach = torch.rand(2, 4, 3) * 10 + 1
        ach[..., 0] = 0
        is_s = s(torch.tensor([0.0, 5.0, 5.0]), ach)
        if s.rate_achieved_past[0].item() == 0.0 and fz is None:
            fz = t
            print(f"  [flush_denormal=True] UT0 avg rate 0 at slot {t}; UT0 scheduled share this slot {is_s[..., 0, 0].float().mean().item():.2f}")
    print(f"  [flush_denormal=True] UT0 share in final slot {is_s[..., 0, 0].float().mean().item():.2f}")
    torch.set_flush_denormal(False)
