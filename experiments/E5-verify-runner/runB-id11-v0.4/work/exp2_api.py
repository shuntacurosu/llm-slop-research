"""exp2: PFSchedulerSUMIMO via public API. UT0 has achievable rate 0 on every RE
of every slot; UT1..3 positive (seeded). rate_last_slot is computed as in
tutorials/sys/Scheduling.ipynb (sum of achievable rate over scheduled REs).
Modes: cpu eager, cuda eager, cuda torch.compile (as in End-to-End / SYS_Meets_RT),
cpu eager with torch.set_flush_denormal(True), and a control with a patched call
(clamp_min) under FTZ."""
import sys, torch
import sionna.sys.scheduling as sched_mod
from sionna.sys import PFSchedulerSUMIMO
print("scheduling module:", sched_mod.__file__)

NUM_UT, NSYM, NFREQ = 4, 2, 4
NUM_SLOTS = int(sys.argv[2]) if len(sys.argv) > 2 else 6000

def run(mode, patch=False):
    device = "cuda:0" if mode.startswith("cuda") else "cpu"
    torch.manual_seed(1234)
    ftz = mode == "cpu_ftz"
    torch.set_flush_denormal(ftz)
    sch = PFSchedulerSUMIMO(NUM_UT, NFREQ, NSYM, precision="single", device=device)
    if patch:
        orig_div = torch.Tensor.__truediv__
        # control: replace PF metric division with clamp_min(eps) denominator
        def call_patched(self, rate_last_slot, rate_achievable_curr_slot, **kw):
            beta = self._beta_value
            new = beta * self._rate_achieved_past + (1 - beta) * rate_last_slot.to(self.dtype)
            self._rate_achieved_past.copy_(new)
            pf = rate_achievable_curr_slot.to(self.dtype) / new.clamp_min(torch.finfo(self.dtype).tiny)[..., None, None, :]
            self._pf_metric.copy_(pf)
            s = torch.argmax(self._pf_metric, dim=-1)
            out = torch.nn.functional.one_hot(s, num_classes=self._num_ut).unsqueeze(-1)
            return out.expand(*out.shape[:-1], self._num_streams_per_ut).to(torch.bool)
        sch.call = call_patched.__get__(sch)
    f = (lambda a, b: sch(a, b))
    if mode == "cuda_compile":
        f = torch.compile(f)
    rate_last = torch.zeros(NUM_UT, device=device)
    first_nan = None; first_ut0 = None; ut0_res_after = 0; total_res_after = 0
    zero_T_slot = None
    per_ut_after = torch.zeros(NUM_UT, dtype=torch.long)
    for t in range(1, NUM_SLOTS + 1):
        ach = torch.rand(NSYM, NFREQ, NUM_UT, device=device) * 4.5 + 0.5
        ach[..., 0] = 0.0
        is_s = f(rate_last, ach)
        re = torch.all(is_s, dim=-1)                      # [sym, freq, ut]
        rate_last = torch.sum(re.float() * ach, dim=(0, 1))
        cnt = re.sum(dim=(0, 1)).cpu()
        T0 = sch.rate_achieved_past[0].item()
        if zero_T_slot is None and T0 == 0.0: zero_T_slot = t
        if first_nan is None and torch.isnan(sch.pf_metric).any().item(): first_nan = t
        if first_ut0 is None and cnt[0] > 0: first_ut0 = t
        if t > NUM_SLOTS - 100:
            per_ut_after += cnt
    torch.set_flush_denormal(False)
    print(f"[{mode}{' +patch' if patch else ''}] T0_final={sch.rate_achieved_past[0].item():.4e} "
          f"slot_T0==0:{zero_T_slot} first_NaN_slot:{first_nan} first_slot_UT0_scheduled:{first_ut0} "
          f"REs per UT in last 100 slots:{per_ut_after.tolist()} "
          f"last rate_last_slot:{[round(x,3) for x in rate_last.cpu().tolist()]}")

modes = sys.argv[1].split(",")
for m in modes:
    if m.endswith("+patch"):
        run(m[:-6], patch=True)
    else:
        run(m)
