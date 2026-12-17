"""Verify findings #2 (uplink order) and #5 (num_ut = max(shape))."""
import torch
import sionna.sys.utils as U
from sionna.sys import get_pathloss, open_loop_uplink_power_control

print("get_pathloss from:", U.__file__)
torch.manual_seed(0)

# ---------------- #2 ----------------
# Uplink: rx = BS (2), tx = UT (4). association[i, j] = 1 if BS i serves UT j
assoc = torch.tensor([[0, 1, 1, 0], [1, 0, 0, 1]], dtype=torch.int32)
num_rx, num_tx = assoc.shape
num_sym = 2
# Construct h_freq with deterministic, distinct per-pair gain
gain = torch.tensor([[1e-8, 2e-8, 3e-8, 4e-8], [5e-8, 6e-8, 7e-8, 8e-8]])
h = torch.ones(1, num_rx, 1, num_tx, 1, num_sym, 4, dtype=torch.complex64)
h = h * gain.sqrt().reshape(1, num_rx, 1, num_tx, 1, 1, 1)
pl_all, pl_serv = get_pathloss(h, rx_tx_association=assoc)
# expected per-UT: for UT j, the serving BS is argmax over column j
serving_bs = assoc.argmax(dim=0)
expected = torch.stack([pl_all[0, serving_bs[j], j] for j in range(num_tx)])
print("#2 serving bs per UT:", serving_bs.tolist())
print("#2 output pathloss_serving [dB]:", (10 * torch.log10(pl_serv[0, :, 0])).tolist())
print("#2 expected per-UT     [dB]:", (10 * torch.log10(expected[:, 0])).tolist())
print("#2 allclose:", torch.allclose(pl_serv[0], expected))
# which UT does each output row correspond to?
rows = []
for u in range(num_tx):
    for j in range(num_tx):
        if torch.allclose(pl_serv[0, u], expected[j]):
            rows.append(j)
print("#2 output row u corresponds to UT:", rows)

# Downstream: open-loop UL power control (public API)
nalloc = torch.full((num_tx,), 12)
p_bug = open_loop_uplink_power_control(pl_serv[0, :, 0], nalloc, alpha=1.0, p0_dbm=-90., ut_max_power_dbm=26.)
p_ok = open_loop_uplink_power_control(expected[:, 0], nalloc, alpha=1.0, p0_dbm=-90., ut_max_power_dbm=26.)
print("#2 UL power per UT (from get_pathloss) [dBm]:", (10 * torch.log10(p_bug) + 30).tolist())
print("#2 UL power per UT (correct pathloss)  [dBm]:", (10 * torch.log10(p_ok) + 30).tolist())


# Control: patched selection in TX-major order when users are columns
def get_pathloss_patched(h_freq, a):
    pl_all, _ = get_pathloss(h_freq)
    if a.shape[1] > a.shape[0]:  # users on tx dimension
        idx = a.argmax(dim=0)  # serving rx for each tx
        return pl_all, pl_all[..., idx, torch.arange(a.shape[1]), :]
    return get_pathloss(h_freq, a)


_, pl_fix = get_pathloss_patched(h, assoc)
print("#2 control (tx-major) allclose:", torch.allclose(pl_fix[0], expected))

# Sorted association (as in tutorial) -> fine
assoc_sorted = torch.tensor([[1, 1, 0, 0], [0, 0, 1, 1]], dtype=torch.int32)
_, pls = get_pathloss(h, rx_tx_association=assoc_sorted)
sb = assoc_sorted.argmax(0)
exp_s = torch.stack([pl_all[0, sb[j], j] for j in range(num_tx)])
print("#2 sorted association allclose:", torch.allclose(pls[0], exp_s))

# Square uplink case: 2 BS, 2 UT, UT0 served by BS1, UT1 by BS0 (anti-diagonal)
assoc_sq = torch.tensor([[0, 1], [1, 0]], dtype=torch.int32)
h2 = h[:, :, :, :2]
pa2, ps2 = get_pathloss(h2, rx_tx_association=assoc_sq)
# As uplink (users = tx): UT j served by rx argmax col j
sbu = assoc_sq.argmax(0)
exp_ul = torch.stack([pa2[0, sbu[j], j] for j in range(2)])
sbd = assoc_sq.argmax(1)
exp_dl = torch.stack([pa2[0, i, sbd[i]] for i in range(2)])
print("#2 square anti-diag: matches uplink order:", torch.allclose(ps2[0], exp_ul), " matches downlink order:", torch.allclose(ps2[0], exp_dl))

# ---------------- #5 ----------------
# Downlink: rx = UT (2), tx = BS sectors (3)
assoc5 = torch.tensor([[1, 0, 0], [0, 0, 1]], dtype=torch.int32)
h5 = torch.randn(1, 2, 1, 3, 1, 2, 4, dtype=torch.complex64)
try:
    out = get_pathloss(h5, rx_tx_association=assoc5)
    print("#5 no error; shape", out[1].shape)
except Exception as e:
    print("#5 raised:", type(e).__name__, e)


# Control: count users as rows (downlink) -> works
def get_pathloss_patched5(h_freq, a, users_on_rx=True):
    pl_all, _ = get_pathloss(h_freq)
    if users_on_rx:
        assert bool((a.sum(1) == 1).all())
        idx = a.argmax(dim=1)
        return pl_all, pl_all[..., torch.arange(a.shape[0]), idx, :]


pa5, ps5 = get_pathloss_patched5(h5, assoc5)
print("#5 control patched: shape", tuple(ps5.shape), "values ok:",
      torch.allclose(ps5[0, 0], pa5[0, 0, 0]) and torch.allclose(ps5[0, 1], pa5[0, 1, 2]))

# Uplink analogue: 3 BS rx, 2 UT tx
assoc5u = assoc5.T.contiguous()
h5u = torch.randn(1, 3, 1, 2, 1, 2, 4, dtype=torch.complex64)
try:
    get_pathloss(h5u, rx_tx_association=assoc5u)
    print("#5 uplink 3BS/2UT no error")
except Exception as e:
    print("#5 uplink 3BS/2UT raised:", type(e).__name__, e)

# A wrong association that passes the check: 3 UT x 2 BS downlink, UT0 attached to both BS, UT2 none
bad = torch.tensor([[1, 1], [1, 0], [0, 0]], dtype=torch.int32)
hb = torch.randn(1, 3, 1, 2, 1, 2, 4, dtype=torch.complex64)
try:
    _, psb = get_pathloss(hb, rx_tx_association=bad)
    print("#5 invalid association (UT0 two links, UT2 none) accepted; output shape", tuple(psb.shape))
except Exception as e:
    print("#5 invalid association raised", e)
