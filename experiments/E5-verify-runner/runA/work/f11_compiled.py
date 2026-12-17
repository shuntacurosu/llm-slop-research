"""#11 under torch.compile (tutorial compiles the simulation loop)."""
import sys
import torch
from sionna.phy import config
from sionna.sys import PFSchedulerSUMIMO

dev = sys.argv[1]
config.device = dev
torch.manual_seed(0)
s = PFSchedulerSUMIMO(3, 4, 2, beta=0.98, device=dev)


@torch.compile
def step(last, ach):
    is_s = s(last, ach)
    return is_s, (is_s[..., 0].float() * ach).sum(dim=(0, 1))


last = torch.zeros(3, device=dev)
fz = fs = None
for t in range(7000):
    ach = torch.rand(2, 4, 3, device=dev) * 10 + 1
    ach[..., 0] = 0
    is_s, last = step(last, ach)
    r0 = s.rate_achieved_past[0].item()
    if r0 == 0.0 and fz is None:
        fz = t
    if is_s[..., 0, 0].any() and fs is None:
        fs = t
print(f"{dev} compiled: UT0 avg rate first 0 at {fz}; final {r0!r}; UT0 first scheduled at {fs}; final share {is_s[..., 0, 0].float().mean().item():.2f}")
