"""exp5: control for the second proposed fix (nan_to_num before argmax),
beta=0.5 single, cpu eager and cuda torch.compile, same setting as exp3.
Also: unpatched run in the same script for direct comparison."""
import torch
import sionna.sys.scheduling as sched_mod
from sionna.sys import PFSchedulerSUMIMO
print("scheduling module:", sched_mod.__file__)
NUM_UT, NSYM, NFREQ = 4, 2, 4
calls = {"n": 0}
orig_argmax = torch.argmax
def run(mode, patch):
    device = "cuda:0" if mode.startswith("cuda") else "cpu"
    torch.manual_seed(1234)
    sch = PFSchedulerSUMIMO(NUM_UT, NFREQ, NSYM, beta=0.5, device=device)
    if patch:
        # monkeypatch the module-level torch.argmax used at scheduling.py:241
        class _T: pass
        def argmax_nan_to_num(x, dim=None):
            calls["n"] += 1
            return orig_argmax(torch.nan_to_num(x, nan=0.0), dim=dim)
        sched_mod.torch.argmax = argmax_nan_to_num
    try:
        f = (lambda a, b: sch(a, b))
        if mode == "cuda_compile":
            torch._dynamo.reset(); f = torch.compile(f)
        rate_last = torch.zeros(NUM_UT, device=device)
        first_nan = first_ut0 = zero_T = None
        last = torch.zeros(NUM_UT, dtype=torch.long)
        for t in range(1, 401):
            ach = torch.rand(NSYM, NFREQ, NUM_UT, device=device) * 4.5 + 0.5
            ach[..., 0] = 0.0
            re = torch.all(f(rate_last, ach), dim=-1)
            rate_last = torch.sum(re.float() * ach, dim=(0, 1))
            cnt = re.sum(dim=(0, 1)).cpu()
            if zero_T is None and sch.rate_achieved_past[0].item() == 0.0: zero_T = t
            if first_nan is None and torch.isnan(sch.pf_metric).any().item(): first_nan = t
            if first_ut0 is None and cnt[0] > 0: first_ut0 = t
            if t > 350: last += cnt
        print(f"[{mode:12s} {'nan_to_num patch' if patch else 'original        '}] slot_T0==0:{zero_T} "
              f"first_NaN_in_pf_metric:{first_nan} first_UT0_sched:{first_ut0} REs/UT last50:{last.tolist()}")
    finally:
        sched_mod.torch.argmax = orig_argmax
for mode in ["cpu", "cuda_compile"]:
    run(mode, False)
    calls["n"] = 0
    run(mode, True)
    print("   patched argmax calls (python-level):", calls["n"])
