"""Findings 9 (batch_size tuple) and 11 (PF metric NaN after long zero-rate)."""
import torch
from common import header
from sionna.sys import PFSchedulerSUMIMO, OuterLoopLinkAdaptation, PHYAbstraction
header(PFSchedulerSUMIMO)

# ---------------- Finding 9 ----------------
for bs in [(2,), torch.Size([2]), (), [2], 2, None]:
    try:
        s = PFSchedulerSUMIMO(3, 4, 2, batch_size=bs, device="cpu")
        shape = list(bs) if isinstance(bs, (tuple, list, torch.Size)) else ([] if bs is None else [bs])
        out = s(torch.ones(shape + [3]), torch.rand(shape + [2, 4, 3]))
        print(f"[F9] batch_size={bs!r}: OK out shape {tuple(out.shape)}")
    except Exception as e:
        print(f"[F9] batch_size={bs!r}: {type(e).__name__}: {str(e)[:90]}")
pa = PHYAbstraction(device="cpu")
for bs in [(2, 3), [2, 3]]:
    try:
        o = OuterLoopLinkAdaptation(pa, num_ut=4, batch_size=bs, device="cpu")
        m = o(torch.full((2, 3, 4), 100))
        print(f"[F9] OLLA batch_size={bs!r}: OK internal _batch_size={o._batch_size} out {tuple(m.shape)}")
    except Exception as e:
        print(f"[F9] OLLA batch_size={bs!r}: {type(e).__name__}: {str(e)[:90]}")

# ---------------- Finding 11 ----------------
for dev in ["cpu", "cuda:0"]:
    for prec in ["single", "double"]:
        sch = PFSchedulerSUMIMO(num_ut=3, num_freq_res=4, num_ofdm_sym=2, beta=0.98, precision=prec, device=dev)
        dt = torch.float32 if prec == "single" else torch.float64
        ach = torch.ones(2, 4, 3, dtype=dt, device=dev); ach[..., 0] = 0.0  # UT0: zero achievable rate everywhere
        first_nan = None; first_zero = None; ut0_sched_slots = 0
        n_slots = 6000 if prec == "single" else 40000
        for t in range(n_slots):
            # rate_last_slot: UT0 never gets rate (0); others get rate proportional to their scheduled REs
            if t == 0:
                last = torch.zeros(3, dtype=dt, device=dev)
            is_s = sch(last, ach)
            last = (is_s[..., 0].to(dt) * ach).sum(dim=(0, 1))
            past0 = sch.rate_achieved_past[0].item()
            if first_zero is None and past0 == 0.0: first_zero = t
            if first_nan is None and torch.isnan(sch.pf_metric).any(): first_nan = t
            if is_s[..., 0, 0].any(): ut0_sched_slots += 1
        print(f"[F11] {dev} {prec}: after {n_slots} slots, UT0 rate_achieved_past={sch.rate_achieved_past[0].item():.3e}, "
              f"first exactly-0 slot={first_zero}, first NaN metric slot={first_nan}, slots where UT0 got any RE={ut0_sched_slots}")
# Forced-zero control: if past rate is exactly 0, argmax picks NaN entry
sch = PFSchedulerSUMIMO(3, 4, 2, device="cpu")
sch._rate_achieved_past.copy_(torch.tensor([0.0, 1.0, 1.0]))
ach = torch.ones(2, 4, 3); ach[..., 0] = 0.0
is_s = sch(torch.zeros(3), ach)
print("[F11-control] forced past rate [0,1,1] (beta*0 + 0 = 0): pf_metric UT0 =", sch.pf_metric[0, 0, 0].item(),
      "UT0 scheduled on", int(is_s[..., 0, 0].sum()), "of", is_s[..., 0, 0].numel(), "REs")
# Denormal floor: fixed point of x <- fl(0.98*x)
x = torch.tensor(1.0)
for _ in range(10000): x = 0.98 * x
print("[F11] float32 fixed point of x<-0.98*x from 1.0:", x.item(), "=", x.item() / 2**-149, "x 2^-149;  flush_denormal set?", torch.get_default_dtype())
import torch as _t
_t.set_flush_denormal(True)
x = torch.tensor(1.0)
for _ in range(10000): x = 0.98 * x
print("[F11] with torch.set_flush_denormal(True):", x.item())
_t.set_flush_denormal(False)
