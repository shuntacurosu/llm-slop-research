"""Findings 9, 11, 16: PF scheduler batch_size / NaN metric, OLLA.reset defaults."""
import torch
import sionna.sys.scheduling as sch
import sionna.sys.link_adaptation as la
from sionna.phy import config
from sionna.sys import PFSchedulerSUMIMO, PHYAbstraction, OuterLoopLinkAdaptation

config.device = "cpu"
print("scheduling module:", sch.__file__, "| link_adaptation module:", la.__file__)

# ---------------- Finding 9 ----------------
print("\n--- Finding 9 ---")
for bs in ([2], 2, (2,), torch.Size([2]), ()):
    try:
        s = PFSchedulerSUMIMO(3, 4, 2, batch_size=bs)
        shp = list(bs) if not isinstance(bs, int) else [bs]
        out = s(torch.ones(*shp, 3), torch.rand(*shp, 2, 4, 3))
        print(f"batch_size={bs!r}: OK, output shape {tuple(out.shape)}")
    except Exception as e:
        print(f"batch_size={bs!r}: {type(e).__name__}: {e}")
phy = PHYAbstraction()
for bs in ([2, 3], (2, 3), 2):
    try:
        olla = OuterLoopLinkAdaptation(phy, num_ut=4, batch_size=bs)
        shp = list(bs) if not isinstance(bs, int) else [bs]
        out = olla(torch.full(shp + [4], 100))
        print(f"OLLA batch_size={bs!r}: OK, output shape {tuple(out.shape)}")
    except Exception as e:
        print(f"OLLA batch_size={bs!r}: {type(e).__name__}: {e}")

# ---------------- Finding 11 ----------------
print("\n--- Finding 11 ---")


def run_pf(num_slots, clamp=False, dtype_prec=None):
    config.seed = 1
    s = PFSchedulerSUMIMO(num_ut=3, num_freq_res=4, num_ofdm_sym=2, beta=0.98, precision=dtype_prec)
    ach = torch.tensor([0.0, 1.0, 2.0]).expand(2, 4, 3).clone()  # UT0: zero achievable rate everywhere
    rate_last = torch.zeros(3)
    first_nan = None
    for t in range(num_slots):
        if clamp:
            s._rate_achieved_past.clamp_(min=1e-30)  # control: keep denominator > 0
        sched = s(rate_last, ach)[..., 0]  # [sym, freq, ut]
        if first_nan is None and torch.isnan(s.pf_metric).any():
            first_nan = t
        rate_last = (sched.to(ach.dtype) * ach).sum(dim=(0, 1))
    return first_nan, s.rate_achieved_past.tolist(), sched.sum(dim=(0, 1)).tolist(), rate_last.tolist()


for n in (1000, 5000, 5200, 6000):
    fn, past, share, rl = run_pf(n)
    print(f"{n} slots (float32): first NaN metric at slot {fn}; rate_achieved_past {['%.3g' % p for p in past]}; "
          f"REs per UT in last slot {share}; achieved rate last slot {rl}")
fn, past, share, rl = run_pf(6000, clamp=True)
print(f"[control clamp] 6000 slots: first NaN {fn}; REs per UT in last slot {share}; achieved rate {rl}")
fn, past, share, rl = run_pf(6000, dtype_prec="double")
print(f"[double precision] 6000 slots: first NaN {fn}; REs per UT {share}")
# theoretical: 0.98^t reaching 0 in float32
x = torch.tensor(1.0)
for t in range(20000):
    x = 0.98 * x
    if x == 0:
        print("float32: 0.98^t == 0 first at t =", t + 1)
        break

# ---------------- Finding 16 ----------------
print("\n--- Finding 16 ---")
olla = OuterLoopLinkAdaptation(phy, num_ut=2, sinr_eff_init=torch.tensor([0.0, 10.0]))
print("ctor(sinr_eff_init=[0,10]) sinr_eff_db_last:", olla.sinr_eff_db_last.tolist())
olla.reset(sinr_eff_init=torch.tensor([0.0, 10.0]))
print("reset(sinr_eff_init=[0,10]) sinr_eff_db_last:", olla.sinr_eff_db_last.tolist())
try:
    OuterLoopLinkAdaptation(phy, num_ut=2, sinr_eff_init_fill=0.0)
except Exception as e:
    print("ctor(sinr_eff_init_fill=0) raised:", type(e).__name__, e)
olla.reset(sinr_eff_init=0.0, sinr_eff_init_fill=0.0)
print("reset(0, fill=0) sinr_eff_db_last:", olla.sinr_eff_db_last.tolist())
mcs_hist = []
for t in range(3):
    mcs_hist.append(olla(torch.tensor([672, 672]), harq_feedback=torch.tensor([-1, -1])).tolist())
print("subsequent MCS (no feedback):", mcs_hist)
olla.reset()
print("reset() default -> sinr_eff_db_last:", olla.sinr_eff_db_last.tolist(), "MCS:", olla(torch.tensor([672, 672])).tolist())
olla2 = OuterLoopLinkAdaptation(phy, num_ut=2)
print("fresh ctor default -> sinr_eff_db_last:", olla2.sinr_eff_db_last.tolist(), "MCS:", olla2(torch.tensor([672, 672])).tolist())
