"""Finding 11: when does rate_achieved_past reach exactly 0 (-> NaN PF metric)?"""
import sys
import torch
import sionna.sys.scheduling as sch
from sionna.phy import config
from sionna.sys import PFSchedulerSUMIMO
print("scheduling module:", sch.__file__)


def run(dev, beta=0.98, slots=6000, flush=False, compile_=False):
    config.device = dev
    config.seed = 1
    torch.set_flush_denormal(flush)
    s = PFSchedulerSUMIMO(num_ut=3, num_freq_res=4, num_ofdm_sym=2, beta=beta)
    ach = torch.tensor([0.0, 1.0, 2.0], device=dev).expand(2, 4, 3).clone()
    rate_last = torch.zeros(3, device=dev)
    step = torch.compile(s) if compile_ else s
    first_nan, starve_from = None, None
    for t in range(slots):
        sched = step(rate_last, ach)[..., 0]
        if first_nan is None and torch.isnan(s.pf_metric).any():
            first_nan = t
        share = sched.sum(dim=(0, 1))
        if starve_from is None and share[0] == 8:
            starve_from = t
        rate_last = (sched.to(ach.dtype) * ach).sum(dim=(0, 1))
    torch.set_flush_denormal(False)
    return dict(first_nan=first_nan, ut0_gets_all_REs_from=starve_from, past0=s.rate_achieved_past[0].item(),
                last_REs=share.tolist(), last_rates=rate_last.tolist())

cases = [("cpu", dict()), ("cpu", dict(flush=True)), ("cpu", dict(beta=0.5, slots=400)),
         ("cpu", dict(beta=0.6, slots=400)), ("cuda:0", dict()), ("cuda:0", dict(beta=0.5, slots=400))]
if len(sys.argv) > 1 and sys.argv[1] == "compile":
    cases = [("cuda:0", dict(compile_=True))]
for dev, kw in cases:
    print(dev, kw, "->", run(dev, **kw))
