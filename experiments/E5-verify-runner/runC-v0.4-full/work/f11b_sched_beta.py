"""Finding 11, contract-valid paths to exactly-zero average rate: beta <= 0.5 (round-half-even on denormals), or flush-denormal mode."""
import torch
from common import header
from sionna.sys import PFSchedulerSUMIMO
header(PFSchedulerSUMIMO)

def run(beta, n_slots, dev="cpu", prec="single", ftz=False, zero_ut=True):
    torch.set_flush_denormal(ftz)
    sch = PFSchedulerSUMIMO(num_ut=3, num_freq_res=4, num_ofdm_sym=2, beta=beta, precision=prec, device=dev)
    dt = torch.float32 if prec == "single" else torch.float64
    ach = torch.ones(2, 4, 3, dtype=dt, device=dev)
    if zero_ut: ach[..., 0] = 0.0
    last = torch.zeros(3, dtype=dt, device=dev)
    first_nan = None; res_per_ut = torch.zeros(3)
    for t in range(n_slots):
        is_s = sch(last, ach)
        last = (is_s[..., 0].to(dt) * ach).sum(dim=(0, 1))
        if first_nan is None and torch.isnan(sch.pf_metric).any(): first_nan = t
        if t >= n_slots - 100: res_per_ut += is_s[..., 0].sum(dim=(0, 1)).cpu().float()
    torch.set_flush_denormal(False)
    return first_nan, res_per_ut.tolist(), last.tolist()

for beta, n, dev, prec, ftz in [(0.98, 6000, "cpu", "single", False), (0.98, 6000, "cpu", "single", True),
                               (0.6, 2000, "cpu", "single", False), (0.5, 2000, "cpu", "single", False),
                               (0.5, 2000, "cuda:0", "single", False), (0.3, 2000, "cpu", "single", False),
                               (0.5, 3000, "cpu", "double", False)]:
    fn, res, last = run(beta, n, dev, prec, ftz)
    print(f"[F11b] beta={beta} {dev} {prec} flush_denormal={ftz}: first NaN slot={fn}; REs per UT in last 100 slots={res}; rate_last_slot={last}")
# control: same beta=0.5 with nan_to_num on metric (monkeypatch argmax input) -> no starvation
import sionna.sys.scheduling as sm
orig_argmax = torch.argmax
def argmax_nan_safe(x, *a, **k):
    return orig_argmax(torch.nan_to_num(x, nan=-1.0), *a, **k)
sm.torch.argmax = argmax_nan_safe
try:
    fn, res, last = run(0.5, 2000)
finally:
    sm.torch.argmax = orig_argmax
print(f"[F11b-control] beta=0.5 cpu single with NaN-safe argmax: first NaN slot={fn}; REs per UT in last 100 slots={res}")
