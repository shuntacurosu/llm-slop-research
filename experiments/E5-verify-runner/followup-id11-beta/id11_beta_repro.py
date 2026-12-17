"""id 11 (PF scheduler): does the past rate reach exactly 0 (-> NaN PF metric) for beta in (0,1)?
Based on E4 base f11b_pf_variants.py, plus a control that floors the past rate (the proposed fix)."""
import torch
import sionna.sys.scheduling as sch
from sionna.phy import config
from sionna.sys import PFSchedulerSUMIMO
print("scheduling module:", sch.__file__)


def run(dev, beta=0.98, slots=6000, flush=False, floor=None):
    config.device = dev
    config.seed = 1
    torch.set_flush_denormal(flush)
    s = PFSchedulerSUMIMO(num_ut=3, num_freq_res=4, num_ofdm_sym=2, beta=beta)
    # UT0 has zero achievable rate on every RE (e.g. out of coverage); UT1, UT2 positive.
    ach = torch.tensor([0.0, 1.0, 2.0], device=dev).expand(2, 4, 3).clone()
    rate_last = torch.zeros(3, device=dev)
    first_nan, starve_from = None, None
    served = torch.zeros(3, device=dev)
    for t in range(slots):
        sched = s(rate_last, ach)[..., 0]
        if floor is not None:
            s._rate_achieved_past.clamp_(min=floor)  # control: proposed fix
        if first_nan is None and torch.isnan(s.pf_metric).any():
            first_nan = t
        share = sched.sum(dim=(0, 1))
        if starve_from is None and share[0] == 8:
            starve_from = t
        rate_last = (sched.to(ach.dtype) * ach).sum(dim=(0, 1))
        if t >= slots - 50:
            served += rate_last
    torch.set_flush_denormal(False)
    return dict(first_nan=first_nan, ut0_gets_all_REs_from=starve_from,
                past0=s.rate_achieved_past[0].item(), last_REs=share.tolist(),
                rate_sum_last50_slots=served.tolist())


cases = [
    ("cpu", dict()),
    ("cpu", dict(beta=0.5, slots=400)),
    ("cpu", dict(beta=0.3, slots=400)),
    ("cpu", dict(beta=0.6, slots=400)),
    ("cpu", dict(beta=0.5, slots=400, floor=1e-30)),
]
if torch.cuda.is_available():
    cases += [("cuda:0", dict(beta=0.5, slots=400)), ("cuda:0", dict(beta=0.5, slots=400, floor=1e-30))]
for dev, kw in cases:
    print(dev, kw, "->", run(dev, **kw))
