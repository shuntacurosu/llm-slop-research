"""exp3: same setting as exp2 (UT0 achievable rate 0 everywhere) via public API,
sweeping beta within the documented contract (0,1), precision single/double,
cpu eager / cuda eager / cuda torch.compile. Default FP environment (no FTZ).
Control: beta=0.5 with patched call (denominator clamp_min) -> symptom must vanish."""
import sys, torch, torch._dynamo
from torch._dynamo.utils import counters
import sionna.sys.scheduling as sched_mod
from sionna.sys import PFSchedulerSUMIMO
print("scheduling module:", sched_mod.__file__, "| flush_denormal default:", end=" ")
x = torch.tensor([1e-44]); print("denormal kept on cpu:", (x * 1.0).item() != 0.0)

NUM_UT, NSYM, NFREQ = 4, 2, 4

def patched_call(self, rate_last_slot, rate_achievable_curr_slot, **kw):
    patched_call.n += 1
    beta = self._beta_value
    new = beta * self._rate_achieved_past + (1 - beta) * rate_last_slot.to(self.dtype)
    self._rate_achieved_past.copy_(new)
    pf = rate_achievable_curr_slot.to(self.dtype) / new.clamp_min(torch.finfo(self.dtype).tiny)[..., None, None, :]
    self._pf_metric.copy_(pf)
    s = torch.argmax(self._pf_metric, dim=-1)
    out = torch.nn.functional.one_hot(s, num_classes=self._num_ut).unsqueeze(-1)
    return out.expand(*out.shape[:-1], self._num_streams_per_ut).to(torch.bool)
patched_call.n = 0

def run(mode, beta, prec, num_slots, patch=False):
    device = "cuda:0" if mode.startswith("cuda") else "cpu"
    torch.manual_seed(1234)
    sch = PFSchedulerSUMIMO(NUM_UT, NFREQ, NSYM, beta=beta, precision=prec, device=device)
    if patch:
        sch.call = patched_call.__get__(sch)
    f = (lambda a, b: sch(a, b))
    if mode == "cuda_compile":
        torch._dynamo.reset(); counters.clear()
        f = torch.compile(f)
    dt = sch.dtype
    rate_last = torch.zeros(NUM_UT, device=device, dtype=dt)
    zero_T = first_nan = first_ut0 = None
    last = torch.zeros(NUM_UT, dtype=torch.long)
    for t in range(1, num_slots + 1):
        ach = (torch.rand(NSYM, NFREQ, NUM_UT, device=device) * 4.5 + 0.5).to(dt)
        ach[..., 0] = 0.0
        is_s = f(rate_last, ach)
        re = torch.all(is_s, dim=-1)
        rate_last = torch.sum(re.to(dt) * ach, dim=(0, 1))
        cnt = re.sum(dim=(0, 1)).cpu()
        if zero_T is None and sch.rate_achieved_past[0].item() == 0.0: zero_T = t
        if first_nan is None and torch.isnan(sch.pf_metric).any().item(): first_nan = t
        if first_ut0 is None and cnt[0] > 0: first_ut0 = t
        if t > num_slots - 50: last += cnt
    extra = ""
    if mode == "cuda_compile":
        extra = f" dynamo_frames_ok={counters['stats'].get('frames_ok', counters['frames'].get('ok'))} graph_breaks={sum(counters['graph_break'].values())}"
    print(f"[{mode:12s} {prec:6s} beta={beta:<5}{' +patch' if patch else ''}] slots={num_slots} "
          f"T0_final={sch.rate_achieved_past[0].item():.3e} slot_T0==0:{zero_T} first_NaN:{first_nan} "
          f"first_UT0_sched:{first_ut0} REs/UT last50:{last.tolist()} "
          f"rate_last_slot:{[round(v,2) for v in rate_last.cpu().tolist()]}{extra}", flush=True)

modes = sys.argv[1].split(",")
for prec, nslots in [("single", 400), ("double", 1300)]:
    for beta in [0.3, 0.5, 0.6, 0.9, 0.95]:
        for m in modes:
            run(m, beta, prec, nslots)
run("cpu", 0.5, "single", 400, patch=True)
print("patched call invoked", patched_call.n, "times")
if "cuda_compile" in modes:
    patched_call.n = 0
    run("cuda_compile", 0.5, "single", 400, patch=True)
    print("patched call invoked", patched_call.n, "times (compiled: traced once is ok)")
