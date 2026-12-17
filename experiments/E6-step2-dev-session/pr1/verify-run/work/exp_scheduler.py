"""Finding 3: PF scheduler when every user has zero achievable rate on a
resource. New code (work tree) vs old code (HEAD~1), plus a control patch
and the downstream effect on downlink_fair_power_control."""
import torch

from common import banner, load_old

banner()
import sionna.sys.scheduling as new_sched
from sionna.sys import PFSchedulerSUMIMO, downlink_fair_power_control
from sionna.phy.utils import db_to_lin

old_sched = load_old("scheduling")
print("new scheduler from:", new_sched.__file__)
print("old scheduler from:", old_sched.__file__)
assert PFSchedulerSUMIMO is new_sched.PFSchedulerSUMIMO

torch.manual_seed(0)
DEV = "cpu"
num_ut, num_freq_res, num_ofdm_sym = 3, 4, 1

# PRB 0: zero rate for all users. UT0 has zero rate everywhere (out of coverage)
rate = torch.ones(num_ofdm_sym, num_freq_res, num_ut, dtype=torch.float64)
rate[..., 0, :] = 0.0
rate[..., :, 0] = 0.0
print("rate_achievable_curr_slot[0] (rows: PRB, cols: UT):\n", rate[0])


class PatchedScheduler(new_sched.PFSchedulerSUMIMO):
    """Control: resources where all users have null rate are unscheduled."""

    def call(self, rate_last_slot, rate_achievable_curr_slot, **kw):
        is_sched = super().call(rate_last_slot, rate_achievable_curr_slot, **kw)
        any_rate = (rate_achievable_curr_slot.to(self.dtype).max(dim=-1).values > 0)
        return is_sched & any_rate[..., None, None]


def run(cls, label, slots=5):
    s = cls(num_ut=num_ut, num_freq_res=num_freq_res, num_ofdm_sym=num_ofdm_sym,
            beta=0.5, precision="double", device=DEV)
    rate_last = torch.zeros(num_ut, dtype=torch.float64)
    for t in range(slots):
        is_sched = s(rate_last, rate)
        # [num_ofdm_sym, num_freq_res, num_ut]
        re = is_sched.any(dim=-1)
        rate_last = (re.double() * rate).sum(dim=(0, 1))
    num_alloc = re.sum(dim=(0, 1))
    print(f"{label}: slot {slots-1}: PRB->UT map {re[0].int().argmax(-1).tolist()}, "
          f"PRB0 scheduled UTs {re[0, 0].nonzero().flatten().tolist()}, "
          f"num_allocated_re per UT {num_alloc.tolist()}, "
          f"pf_metric PRB0 {s.pf_metric[0, 0].tolist()}")
    return num_alloc


na_new = run(new_sched.PFSchedulerSUMIMO, "new")
na_old = run(old_sched.PFSchedulerSUMIMO, "old")
na_ctl = run(PatchedScheduler, "control (unschedule all-zero PRBs)")

# Also: all users zero everywhere at the first slot (rate_achieved_past == 0)
s_old = old_sched.PFSchedulerSUMIMO(num_ut=num_ut, num_freq_res=1, num_ofdm_sym=1,
                                    beta=0.5, precision="double", device=DEV)
s_new = new_sched.PFSchedulerSUMIMO(num_ut=num_ut, num_freq_res=1, num_ofdm_sym=1,
                                    beta=0.5, precision="double", device=DEV)
z = torch.zeros(1, 1, num_ut, dtype=torch.float64)
for nm, s in (("old", s_old), ("new", s_new)):
    r = s(torch.zeros(num_ut, dtype=torch.float64), z)
    print(f"{nm}: all-zero rates, past=0: scheduled UT {r[0,0].any(-1).nonzero().flatten().tolist()}"
          f", pf_metric {s.pf_metric.flatten().tolist()}")

# ---------------- downstream: downlink power control ------------------------
print("\nDownstream: downlink_fair_power_control (56 dBm, rho=0.5, fairness=0)")
pathloss = db_to_lin(torch.tensor([100.0, 100.0, 103.0], dtype=torch.float64),
                     precision="double")
for label, na in (("new/old scheduler", na_new), ("control", na_ctl)):
    txp, util = downlink_fair_power_control(
        pathloss, interference_plus_noise=1e-13, num_allocated_re=na.double(),
        bs_max_power_dbm=56.0, guaranteed_power_ratio=0.5, fairness=0.0,
        precision="double")
    tot = txp.sum()
    print(f"{label}: num_allocated_re {na.tolist()}  tx_power[W] "
          f"{[round(x, 3) for x in txp.tolist()]} (sum {tot:.2f})  "
          f"share UT0 {txp[0] / tot:.3f}  utility {[round(x, 4) for x in util.tolist()]}")
print("Note: utility of UT0 is computed by power control from pathloss; the"
      " scheduler's achievable rate of UT0 on its RE is 0.")
